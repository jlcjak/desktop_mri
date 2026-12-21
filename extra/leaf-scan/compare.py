"""Turn the original ideal reconstruction beside a synthetic instrument volume.
Only the detector-derived fields are used in each panel. Reuses the project's
existing volume renderer. No leaf mesh, masks or inferred surface are used here.
"""

import os
import subprocess
import argparse
from simulate import D, X, read, linear, C, np
from scipy.ndimage import gaussian_filter, map_coordinates
from PIL import Image, ImageFont, ImageDraw


def data():
    ideal = np.load(X / "engineering/results/ideal-volume.npz")["volume"]
    # Preserve the exact film display sharpening for the left panel, only.
    ideal = (ideal + 0.91 * (ideal - gaussian_filter(ideal, 3.8))) / 1.135 / 0.00048
    p, _, k, j = read("full")
    m = linear(k, p, C, 121, 121).real
    s = 0.45
    a = gaussian_filter(m, (s * 121 / p.fovz, s * 121 / p.fov, s * 121 / p.fov), mode="constant")
    # Both displays on the film's 24 mm cubic grid. Zero outside the acquired field.
    z, y, x = np.mgrid[-60:61, -60:61, -60:61].astype(np.float32)
    q = map_coordinates(
        a,
        np.array([z * 24 / p.fovz + 60, y * 24 / p.fov + 60, x * 24 / p.fov + 60]),
        order=1,
        mode="constant",
        cval=0.0,
    )
    assert np.isclose(q[60, 60, 60], a[60, 60, 60])
    return np.ascontiguousarray([ideal, q / q.max()], dtype=np.float32)


def cuda_source():
    # Adapt the same trilinear sampler, transfer function, surface normals and
    # camera from the original C++ film renderer into an in-memory CUDA loop.
    src = (X / "studio/volume.cpp").read_text()
    geom = src[src.index("struct Vec {") : src.index("struct Volume {")]
    geom = geom.replace("    Vec ", "    __device__ Vec ").replace(
        "    float dot", "    __device__ float dot"
    )
    for f in ("sat", "smooth", "lerp"):
        geom = geom.replace("float " + f + "(", "__device__ float " + f + "(")
    src = src[src.index("    inline float sample") : src.index("int main")]
    src = (
        src.replace("data.data()", "data")
        .replace("inline float sample", "__device__ float sample")
        .replace("    Vec normal", "    __device__ Vec normal")
    )
    src = src.replace("    Camera(", "    __device__ Camera(").replace(
        "    Vec render(", "    __device__ Vec render("
    )
    src = src.replace("max(", "fmaxf(")
    return (
        geom.replace("min(", "fminf(").replace("max(", "fmaxf(")
        + """
struct Volume {
    const float* data;
"""
        + src
        + """
extern "C" __global__ void cast(const float *values,unsigned char *out,int w,int h,float angle) {
    int col=blockIdx.x*blockDim.x+threadIdx.x;
    int row=blockIdx.y*blockDim.y+threadIdx.y;
    if(col>=w*2 || row>=h) return;
    int side=col/w;
    Volume vol={values+side*(N*N*N)};
    Camera cam(angle, -16.0f,7.f,23.2f);
    float u=((col%w)+0.5f-w*0.5f)*cam.fov/w;
    float v=-(row+0.5f-h*0.5f)*cam.fov/w;
    Vec px=cam.render(u,v,vol,1);
    int index=3*(col+2*w*row);
    out[index]=(unsigned char)fminf(px.x+.5f,255.f);
    out[index+1]=(unsigned char)fminf(px.y+.5f,255.f);
    out[index+2]=(unsigned char)fminf(px.z+.5f,255.f);
}"""
    )


def gpu_turns(q, n, w, h):
    import cupy as cp

    kern = cp.RawKernel(cuda_source(), "cast", options=("--std=c++17",))
    src = cp.asarray(q)
    out = cp.empty((h, 2 * w, 3), dtype="uint8")
    for j in range(n):
        kern(
            ((2 * w + 15) // 16, (h + 15) // 16),
            (16, 16),
            (src, out, np.int32(w), np.int32(h), np.float32(17.0 + 360.0 * j / n)),
        )
        yield cp.asnumpy(out)


def cpu_turns(q, n, w, h):
    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        f = tmp / "ray"
        subprocess.run(
            [
                "g++",
                "-std=c++17",
                "-O3",
                "-fopenmp",
                str(X / "studio/volume.cpp"),
                "-lpng",
                "-o",
                str(f),
            ],
            check=True,
        )
        for i in [0, 1]:
            folder = tmp / str(i)
            folder.mkdir()
            (q[i] * 0.00048).astype(np.float32).tofile(folder / "data.bin")
            subprocess.run(
                [
                    f,
                    folder / "data.bin",
                    folder,
                    str(w),
                    str(h),
                    "0",
                    str(n),
                    str(n),
                    "17",
                    "-16",
                    "7",
                    "1",
                ],
                env={**os.environ, "OMP_NUM_THREADS": "8"},
                check=True,
            )
        for j in range(n):
            yield np.concatenate(
                [np.asarray(Image.open(tmp / str(i) / f"f{j:04d}.png")) for i in [0, 1]], axis=1
            )


def layout():
    base = Image.new("RGB", (1920, 1080), (12, 24, 30))
    pen = ImageDraw.Draw(base)

    def label(x, y, t, size=43, bold=False, fill="#F5F5EF"):
        weight = "Bold" if bold else "Regular"
        font = ImageFont.truetype("/usr/share/fonts/noto/NotoSans-" + weight + ".ttf", size)
        pen.text((x, y), t, fill=fill, font=font, anchor="mm")

    label(480, 104, "Ideal reconstruction", 42, True)
    label(1440, 104, "36 mT simulation", 42, True)
    for x, s in [(480, "Original film   /   no noise"), (1440, "Wider 3D scan   /   15 h 38 min")]:
        label(x, 170, s, 29, fill="#A9C6C7")
    pen.line((960, 81, 960, 990), fill="#2E4347", width=2)
    for cx in [480, 1440]:
        sz = round(2 * 940 / 23.2)
        pen.line((cx - sz // 2, 962, cx + sz // 2, 962), fill="#A9C6C7", width=4)
        label(cx, 1001, "2 mm", 25, fill="#A9C6C7")
    return np.asarray(base).copy()


def main():
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--cuda", action="store_true")
    arg.add_argument("--check", action="store_true")
    arg.add_argument("--still", action="store_true")
    a = arg.parse_args()
    q = data()
    if a.check:
        c = next(cpu_turns(q, 1, 640, 456)).astype(float)
        g = next(gpu_turns(q, 1, 640, 456)).astype(float)
        dif = np.abs(c - g)
        print("Mean absolute RGB difference", dif.mean(), "99th percentile", np.percentile(dif, 99))
        assert dif.mean() < 0.2 and np.percentile(dif, 99) < 2
        return
    base = layout()
    n = 1 if a.still else 240
    itr = (gpu_turns if a.cuda else cpu_turns)(q, n, 940, 696)
    if n > 1:
        f = subprocess.Popen(
            [
                "ffmpeg",
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-f",
                "rawvideo",
                "-pix_fmt",
                "rgb24",
                "-s",
                "1920x1080",
                "-r",
                "30",
                "-i",
                "-",
                "-an",
                "-vcodec",
                "libx264",
                "-preset",
                "medium",
                "-threads",
                "6",
                "-pix_fmt",
                "yuv420p",
                "-crf",
                "15",
                "-movflags",
                "+faststart",
                str(D / "leaf.mp4"),
            ],
            stdin=subprocess.PIPE,
        )
    for i, img in enumerate(itr):
        base[218:914, 10:950] = img[:, :940]
        base[218:914, 970:1910] = img[:, 940:]
        if not i:
            Image.fromarray(base).save(D / "leaf.png")
        if n > 1:
            f.stdin.write(base.tobytes())
    if n > 1:
        f.stdin.close()
        if f.wait():
            raise RuntimeError("Encoder failed")


if __name__ == "__main__":
    main()
