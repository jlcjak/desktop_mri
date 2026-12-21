"""Headless offline regression. No browser profile or network services used."""

from playwright.sync_api import sync_playwright
from viewer import groups, Path, OUT, Plan, Cal, np, json
from profiles import evaluate
import argparse
import shutil


def test(path, shots=None):
    results = []
    fail = []
    external = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"), headless=True)
        page = browser.new_page(viewport=dict(width=1312, height=900), offline=True)
        page.on("pageerror", lambda e: fail.append(str(e)))
        page.on(
            "request", lambda r: external.append(r.url) if not r.url.startswith("file:") else None
        )
        page.goto(Path(path).resolve().as_uri())
        page.set_default_timeout(2500)
        if shots:
            page.screenshot(path=str(shots / "application.png"), full_page=True)
        assert not fail, fail
        for i, famil in enumerate(groups):
            page.select_option("#family", str(i))
            for j, item in enumerate(famil["items"]):
                page.locator("#tabs button").nth(j).click()
                key = item["key"]
                with np.load(OUT / (key + ".npz"), allow_pickle=False) as data:
                    k = data["kspace"]
                    m = json.loads(str(data["metadata"]))
                p, c = Plan(**m["plan"]), Cal(**m["cal"])
                assert page.locator("#reading").inner_text() == item["note"]
                rot = p.angles == 1 and not key.startswith(("pattern-", "produce-"))
                vol = p.angles > 1 and p.nz > 1
                for l in range(3 if vol else 1):
                    if vol:
                        page.locator("#planes button").nth(l).click()
                        page.locator("#depth").fill("13")
                    screen = page.evaluate("""()=>{let samples=[];for(let i=0;i<height;i+=13)for(let j=0;j<width;j+=11)
                        samples.push([(j-(width-1)/2)*positionX.range/width,(i-(height-1)/2)*positionY.range/height,pixels[i*width+j]]);
                        return [samples,labels,slice];}""")
                    (u, v, y), _labels, d = np.array(screen[0]).T, screen[1], screen[2]
                    q = np.full_like(u, d)
                    z = np.zeros_like(u)
                    if vol:
                        xyz = [(u, v, q), (u, q, v), (q, u, v)][l]
                    elif p.angles > 1:
                        xyz = (u, v, z)
                    else:
                        xyz = (v, z, u) if rot else (u, z, v)
                    reference = (evaluate(np.column_stack(xyz), p, c) @ k.ravel()).real
                    err = np.max(abs(reference - y))
                    assert err < 1e-6, (key, l, err)
                    results.append(float(err))
        for w in [1440, 1050, 840, 800, 400, 320]:
            page.set_viewport_size(dict(width=w, height=870))
            for i in range(len(groups)):
                page.select_option("#family", str(i))
                rects = page.evaluate("""()=>[document.documentElement.scrollWidth,
                    ...['#curve','#screen'].map(x=>document.querySelector(x).clientWidth)]""")
                assert rects[0] <= w and min(rects[1:]) > 230, (w, rects)
                if i == 3 and shots and w in (1050, 400):
                    page.screenshot(path=str(shots / f"depth{w}.png"), full_page=True)
        page.select_option("#family", "3")
        page.locator("#sweep").click()
        page.wait_for_function("slice > -3.1")
        page.locator("#sweep").click()
        page.locator("#centre").click()
        assert page.evaluate('slice===0 && +$("row").value===0 && stepper===0')
        page.emulate_media(color_scheme="dark")
        page.locator("#screen").click(position=dict(x=140, y=106))
        assert page.evaluate('+$("row").value>0')
        import tempfile
        from export_view import write_run
        from session import Job

        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            for preset in ["detail", "slices"]:
                info = json.loads((OUT / ("wire-" + preset + ".json")).read_text())
                job = Job.load(info["job"])
                with np.load(OUT / ("wire-" + preset + ".npz"), allow_pickle=False) as data:
                    k = data["kspace"]
                meta = dict(
                    flags=["check signal"],
                    linear_noise_mV=info["scatter_mV"],
                    projected_full_scan_minutes=job.plan.seconds / 60,
                )
                write_run(path, k, job.plan, job.cal, "emulated", meta, 1.0)
                plain = browser.new_page(java_script_enabled=False, offline=True)
                plain.goto((path / "view.html").as_uri())
                assert plain.locator("#modelStatus").inner_text() == "Emulation only · QUALITY HOLD"
                plain.close()
                page.goto((path / "view.html").as_uri())
                assert page.locator("#modelStatus").inner_text() == "Emulation only · QUALITY HOLD"
                assert page.locator("#reading").inner_text().endswith("check signal")
                assert page.locator("#top").is_hidden() and page.locator("#tabs").is_hidden()
                assert page.locator("#depthbox").is_visible() == (preset == "slices")
                assert page.evaluate("pixels.every(Number.isFinite) && Math.max(...pixels)>0")
        landing = (OUT.parents[2] / "START-MM.html").resolve().as_uri()
        page.emulate_media(color_scheme="light")
        for w in [1440, 1050, 840, 800, 400, 320]:
            page.set_viewport_size(dict(width=w, height=870))
            page.goto(landing)
            assert page.evaluate("document.documentElement.scrollWidth") <= w
            assert page.locator("figure img").evaluate("el=>el.naturalWidth>0")
            if w in (1440, 400) and shots:
                page.screenshot(path=str(shots / f"start{w}.png"), full_page=True)
        for group, key in [
            (2, "detail-z"),
            (1, "pattern-detail"),
            (8, "slices-step"),
            (6, "deep-local-three"),
        ]:
            page.goto(landing)
            page.locator(f'a[href$="#{key}"]').click()
            page.wait_for_selector("#curve")
            assert page.evaluate("families[selected].items[member].key") == key
            assert page.evaluate("selected") == group
        assert not fail and not external, (fail, external)
        browser.close()
    print(
        len(results),
        "case and plane combinations. Max difference against complex128 direct Fourier sum",
        max(results),
        "mV. 6 widths. No external requests.",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shots", type=Path)
    opt = parser.parse_args()
    test(OUT.parent / "VIEW.html", opt.shots)
