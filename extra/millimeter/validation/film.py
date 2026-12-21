"""Scientific slice cine. Evaluate the signed Fourier image at each physical Z.
The stationary side plane and moving transverse plane use the same measured-space
coefficients. The source is synthetic. No interpolation between hand-drawn views.
"""

from figures import COLOR, INK, LIGHT, MEDIA, TEAL, WHITE, canvas, plt, rule
from mm_study import Cal, OUT, Plan, json, linear, np, save_json
from profiles import weights
from encoding import coords, viewspace, axis
import subprocess
import shutil


def frames(z, name):
    d = np.load(OUT / (name + "-step.npz"), allow_pickle=False)
    m = json.loads(str(d["metadata"]))
    p, c = Plan(**m["plan"]), Cal(**m["cal"])
    k = weights(p) * viewspace(d["kspace"], p, c)
    kx, ky, kz, _ = coords(p, c)
    u = axis(155, p.fov)
    ht = axis(215, p.fovz)
    A = np.exp(2j * np.pi * kx.ravel()[:, None] * u)
    B = np.exp(2j * np.pi * ky.ravel()[:, None] * u)
    F = k.transpose(1, 0, 2).reshape(p.nz, -1)
    xz = (np.exp(2j * np.pi * ht[:, None] * kz) @ F @ A).real
    Y = F @ (A[:, None, :] * B[:, :, None]).reshape(-1, len(u) ** 2)
    xy = (np.exp(2j * np.pi * z[:, None] * kz) @ Y).real.reshape(len(z), len(u), len(u))
    assert np.allclose(xz, linear(d["kspace"], p, c, 155, 215)[:, 77, :].real)
    assert np.allclose(xy[0], xy[-1])
    return p, xz, xy


def plot_movie(name="deep"):
    label, base, limit = {
        "deep": ("15 h 50 min", "depth", 0.0106),
        "slices": ("7 h 35 min    /    1.82 mm depth response", "slices", 0.0185),
    }[name]
    fps = 30
    t = np.linspace(0, 1, 15 * fps)
    # Ease to a short stop at all three inspection levels.
    keys = np.array([0, 0.045, 0.216, 0.28, 0.45, 0.55, 0.72, 0.784, 0.955, 1.0])
    d = np.array([-4, -4, 0, 0, 4, 4, 0, 0, -4, -4], float)
    j = np.clip(np.searchsorted(keys, t, side="right") - 1, 0, len(d) - 2)
    w = (t - keys[j]) / (keys[j + 1] - keys[j])
    z = d[j] + (d[j + 1] - d[j]) * (0.5 - 0.5 * np.cos(w * np.pi))
    p, xz, xy = frames(z, name)
    fig = plt.figure(figsize=(16, 9), dpi=120, facecolor="#f4f4ef")

    def font(x, y, val, size=14, weight=500, color=INK, align="left"):
        return fig.text(
            x / 1600,
            1 - y / 900,
            val,
            ha=align,
            va="center",
            color=color,
            size=size,
            fontweight=weight,
        )

    font(76, 62, "Simulated reconstruction", 24, 650)
    font(1524, 62, "36 mT     /     " + label, 14, 600, TEAL, "right")
    rule(fig, 76, 108, 1448)

    def frame(x, y, size, width, height, arr):
        a = canvas(fig, x, y, size, size * height / width)
        a.set_axis_off()
        im = a.imshow(
            arr,
            cmap=COLOR,
            vmin=0,
            vmax=limit,
            origin="lower",
            interpolation="bilinear",
            extent=(-width / 2, width / 2, -height / 2, height / 2),
        )
        return a, im

    left, _ = frame(153, 154, 483.89, 10.4, 14.4, xz)
    right, img = frame(854, 154, 670, 10.4, 10.4, xy[0])
    font(77, 484, "Z", 14, 700, TEAL)
    font(397, 856, "XZ     /     side", 13, 600, LIGHT, "center")
    font(1189, 856, "XY     /     cross-section", 13, 600, LIGHT, "center")
    axval = font(746, 489, "", 14, 600, TEAL, "center")
    line = left.axhline(z[0], color="#4beaCA", lw=1.5)
    pts = left.scatter([-5.08, 5.08], [z[0], z[0]], s=37, c="#4beaca", edgecolors="none")
    for mark in (-4, 0, 4):
        y = 154 + 670 * (0.5 - mark / 14.4)
        rule(fig, 134, y, 148, height=1.1, color=LIGHT)
        font(
            127, y, ("+" if mark > 0 else "") + str(mark).replace("-", "−"), 10, 500, LIGHT, "right"
        )
    # The moving line indicates a display plane. No physical motors move during acquisition of one shot.
    right.plot([3.56, 4.56], [-4.5, -4.5], color=WHITE, lw=2.2, solid_capstyle="butt")
    right.text(4.06, -4.25, "1 mm", size=11, color=WHITE, ha="center")
    f = MEDIA / (base + ".mp4")
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgba",
        "-s",
        "1920x1080",
        "-r",
        str(fps),
        "-i",
        "-",
        "-an",
        "-vcodec",
        "libx264",
        "-preset",
        "medium",
        "-threads",
        "6",
        "-crf",
        "15",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(f),
    ]
    assert shutil.which("ffmpeg")
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as pipe:
        for i, v in enumerate(z):
            axval.set_y(1 - (154 + 670 * (0.5 - v / 14.4)) / 900)
            axval.set_text(
                "Z   " + ("0.0" if abs(v) < 0.05 else f"{v:+.1f}".replace("-", "−")) + " mm"
            )
            line.set_ydata([v, v])
            pts.set_offsets([[-5.08, v], [5.08, v]])
            img.set_data(xy[i])
            fig.canvas.draw()
            if i == 0:
                fig.savefig(MEDIA / (base + ".png"), dpi=120, facecolor=fig.get_facecolor())
            pipe.stdin.write(fig.canvas.buffer_rgba())
        pipe.stdin.close()
        if pipe.wait():
            raise RuntimeError("Video encoding failed")
    save_json(
        OUT / ("cine.json" if name == "deep" else "slices-cine.json"),
        dict(
            origin="simulated",
            source=name + "-step.npz",
            rate=fps,
            length_s=len(t) / fps,
            plane_mm=z.tolist(),
            centre_XY_pixel_mV=xy[:, 77, 77].tolist(),
            method=__doc__,
        ),
    )
    plt.close(fig)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("preset", choices=["deep", "slices"], default="deep", nargs="?")
    plot_movie(parser.parse_args().preset)
