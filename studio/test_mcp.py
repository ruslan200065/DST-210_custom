"""Live stdio round-trip against Studio with synthetic frames and simulated USB."""

import asyncio
import base64
import json
import os
import sys
import tempfile
import time
import zlib
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from assistant_bridge import config
from mcp_api import TOOLS, endpoint
from studio import Link, QApplication, QFontDatabase, Studio, demo, protocols


async def run(root):
    os.environ["RUSXRAY_RUNTIME"] = root
    app = QApplication([])
    for font in ["segoeui", "segoeuib", "consola"]:
        QFontDatabase.addApplicationFont("C:/Windows/Fonts/" + font + ".ttf")
    w = Studio()
    w.show()
    w.timer.stop()
    b = w.bridge

    def layout():
        for i in range(3):
            app.processEvents()
        assert b.button.isVisible() and not w.note.geometry().intersects(b.button.geometry())
        assert b.button.width() >= b.button.sizeHint().width()

    layout()
    assert not b.server.isListening()

    async def pump():
        while True:
            app.processEvents()
            await asyncio.sleep(0.025)

    task = asyncio.create_task(pump())
    cmd = json.loads(config(False))["mcpServers"]["rusxray"]
    if len(sys.argv) > 1:
        cmd = dict(command=str(Path(sys.argv[1]).resolve()), args=[])
    params = StdioServerParameters(**cmd, env=dict(os.environ))
    try:
        async with stdio_client(params) as (rd, wr), ClientSession(rd, wr) as s:
            await s.initialize()
            assert set(x.name for x in (await s.list_tools()).tools) == set(TOOLS)

            async def call(tool, fail=False, image=False, **args):
                r = await asyncio.wait_for(s.call_tool(tool, args), 12)
                assert bool(r.isError) == fail, (tool, str(r.content)[:400])
                if fail:
                    return
                if image:
                    assert r.content[1].type == "image"
                    assert base64.b64decode(r.content[1].data).startswith(b"\x89PNG")
                    if os.environ.get("MCP_SHOTS"):
                        Path(
                            os.environ["MCP_SHOTS"], args.get("kind", "screen") + ".png"
                        ).write_bytes(base64.b64decode(r.content[1].data))
                return json.loads(r.content[0].text)

            await call("status", fail=True)
            w.demo_mode()
            for i in range(24):
                for m in demo(i):
                    w.accept(time.time(), m)
            w.sync()
            b.open_panel()
            b.enable.setChecked(True)
            layout()
            assert endpoint().exists()
            assert (await call("status"))["source"] == "demo"
            x = await call("read_scope")
            assert x["peak_hz"] == 1000 and not x["clipped"]
            fid = x["frame_id"]
            assert (await call("input_analysis", frame_id=fid))["raw_preserved"]
            for i in range(25, 150):
                w.accept(time.time(), next(demo(i)))
            assert (await call("input_analysis", frame_id=fid))["raw_preserved"]
            peaks = await call("spectrum_peaks", frame_id=fid, limit=3)
            assert peaks["peaks"][0]["hz"] == 1000 and len(peaks["peaks"]) == 3
            iv = await call("measure_window", first=3, last=13, frame_id=fid)
            assert iv["samples"] == 11 and iv["delta_s"] == 10 / x["sample_hz"]
            await call("measure_window", first=11, last=1, frame_id=fid, fail=True)
            cmp = await call("compare_frames", reference_id=fid)
            assert cmp["reference"]["frame_id"] == fid and cmp["synchronous"] is False
            await call("compare_frames", reference_id=fid, frame_id=fid, fail=True)
            await call(
                "display_preview",
                image=True,
                widgets=[dict(kind="peaks", x=0, y=0, w=16, h=5, color="lemon", background="navy")],
            )
            for k in ["scope", "fft"]:
                assert (await call("graph", image=True, kind=k, frame_id=fid))["frame_id"] == fid
            assert (await call("read_meter", samples=3))["samples"] == 3
            await call("graph", image=True, kind="meter")
            assert len((await call("recent_messages", kind="uart", limit=3))["messages"]) == 3
            if os.environ.get("MCP_SHOTS"):
                b.grab().save(str(Path(os.environ["MCP_SHOTS"], "mcp.png")))
            await call("set_mode", mode="scope", fail=True)
            await call("read_meter", samples=-5, fail=True)
            await call("graph", frame_id="unknown", fail=True)
            raw = protocols.example()
            w.accept(
                time.time(),
                dict(
                    t="wave",
                    src="demo",
                    hz=6000000,
                    perVolt=50,
                    zero=128,
                    cnt=len(raw),
                    d=base64.b64encode(raw).decode(),
                ),
            )
            assert "1726" in (await call("decode_frame", profile="can"))["report"]
            w.end()
            assert not endpoint().exists()
            w.reset()
            w.link = Link("TEST")

            def msg(t, **kw):
                w.accept(time.time(), dict(t=t, **kw))

            msg(
                "hello",
                proto=1,
                dev="DST-210",
                fw="RusXray 3.0b1",
                caps=["ctl18", "rx17", "lcd20", "lcd21", "panel22", "lcd30", "theme"],
            )
            q = w.link.tx
            msg("ack", id=q.get_nowait()["id"], ok=True)
            assert q.get_nowait()["do"] == "get"
            msg("state", app="menu")
            msg("theme", name="Iris")
            assert w.panel.theme.currentData() == "Iris" and w.panel.has_themes
            w.panel.theme.setCurrentIndex(w.panel.theme.findData("Daylight"))
            w.panel.apply_theme()
            change = q.get_nowait()
            assert (
                change["do"] == "theme" and change["preview"] == 1 and change["name"] == "Daylight"
            )
            msg("ack", id=change["id"], ok=True)
            b.open_panel()
            b.enable.setChecked(True)
            await call("set_mode", mode="scope", fail=True)
            assert q.empty()
            b.control.setChecked(True)
            layout()
            await call("set_mode", mode="gen", fail=True)
            assert q.empty()

            async def start(tool, cmd, fail=False, image=False, **args):
                pending = asyncio.create_task(call(tool, fail=fail, image=image, **args))
                for i in range(300):
                    if not q.empty():
                        break
                    if pending.done():
                        await pending
                    await asyncio.sleep(0.01)
                req = q.get_nowait()
                assert req["do"] == cmd, req
                return pending, req

            pending, req = await start("set_mode", "app", mode="scope")
            assert req["to"] == "scope" and q.get_nowait()["do"] == "get"
            msg("ack", id=req["id"], ok=True)
            msg("state", app="logger", view="scope")
            assert (await pending)["ack"]
            assert (await call("status"))["lcd_ink_count"] == 64
            w.panel.apply_theme()
            assert q.empty()
            layout_args = dict(layout="fft", primary="peak", secondary="rms", title="Спектр")
            await call("display_layout", fail=True, **layout_args)
            widgets = [
                dict(kind="probe", x=0, y=0, w=16, h=3, text="GND → TP1", color="orange"),
                dict(kind="scope", x=0, y=3, w=16, h=5),
                dict(kind="value", metric="mean", x=0, y=8, w=16, h=4),
            ]
            await call("display_preview", image=True, widgets=widgets)
            await call("display_build", widgets=widgets, fail=True)
            w.desktop.enabled.setChecked(True)
            assert (await call("display_layout", **layout_args))["layout"] == "fft"
            assert (await call("status"))["lcd_supported"]
            assert (await call("display_build", widgets=widgets))["applied_to_studio"]
            await call("display_build", widgets=widgets + [widgets[0]], fail=True)
            state = await call("status")
            assert state["lcd_color"] and state["lcd_layout"]["widgets"][0]["color"] == "orange"
            await call("display_build", widgets=[dict(widgets[0], color="invalid")], fail=True)
            assert (await call("display_undo"))["layout"] == "fft"
            assert (await call("display_auto"))["layout"] == "auto"
            msg("state", app="dmm", panel=8)
            msg("meter", pos=2, unit="V", count=3300, num=True, dp=3, ac="DC")
            assert (await call("panel_data"))["telemetry"]["count"] == 3300
            await call(
                "display_preview",
                image=True,
                widgets=[dict(kind="seven", x=0, y=0, w=16, h=5, metric="reading")],
            )
            msg("state", app="logger", view="scope", panel=9, run="run")
            w.desktop.enabled.setChecked(False)
            ctl = dict(
                tb=6,
                r=6,
                dc=1,
                man=0,
                level=128,
                norm=0,
                fall=0,
                trail=1,
                a=75,
                b=225,
                cur=1,
                zero=2048,
                run="run",
            )
            for tool, args in [
                ("scope_settings", {}),
                ("configure_scope", dict(time_us_div=200, range_index=7, threshold=144)),
                ("scope_action", dict(action="stop")),
            ]:
                pending, req = await start(tool, "ctl", **args)
                msg("ack", id=req["id"] + 99, ok=True)
                if tool == "configure_scope":
                    assert (
                        req["op"] == 5 and req["level"] == 144 and req["tb"] == 7 and req["r"] == 7
                    )
                    ctl.update({k: v for k, v in req.items() if k in ctl})
                msg("ctl", id=req["id"], **ctl)
                assert not pending.done()
                msg("ack", id=req["id"], ok=True)
                assert (await pending)["ack"]
            await call("configure_scope", time_us_div=100, range_index=15, fail=True)
            assert q.empty()
            pending, req = await start("scope_action", "ctl", action="single", fail=True)
            msg("ack", id=req["id"], ok=False)
            await pending
            pending, req = await start("device_screen", "screen", image=True)
            msg("ack", id=req["id"], ok=True)
            for y in range(240):
                msg(
                    "screen",
                    w=320,
                    h=240,
                    y=y,
                    d=base64.b64encode(bytes([255, 0, 0, 63, 255, 255])).decode(),
                )
            assert (await pending)["ack"]
            pending, req = await start("fetch_stopped", "bulk")
            msg("ack", id=req["id"], ok=True)
            msg("capture", cnt=len(raw), cap=4, hz=6000000, perVolt=50, zero=128)
            msg(
                "capdata",
                cap=4,
                at=0,
                cnt=len(raw),
                d=base64.b64encode(raw).decode(),
                crc=zlib.crc32(raw),
            )
            assert (await pending)["capture"] == "full"
            msg("meter", pos=1, num=False, lcd="OL", unit="V")
            assert not (await call("read_meter"))["numeric"]
            # The MCP client can propose a point but cannot confirm physical placement.
            b.control.setChecked(False)
            plan = dict(board="Контроллер", symptom="Не запускается", ground="GND", source="usb")
            await call("board_start", fail=True, **plan)
            b.control.setChecked(True)
            sid = (await call("board_start", **plan))["session"]
            common = dict(
                session=sid,
                after_step=0,
                point="TP1",
                reason="Проверить 5 В",
                metric="dc_v",
                low=4.75,
                high=5.25,
            )
            wizard = w.board
            assert (await call("board_step", **common))["phase"] == "waiting"
            assert q.empty()
            await call("board_step", fail=True, **common)
            await call("board_finish", session=sid, after_step=0, hypotheses=[], fail=True)

            async def begin_step(mode):
                if mode == "dmm" and wizard.j.stage == "waiting":
                    msg("state", app="dmm", panel=8)
                    d = w.desktop
                    d.enabled.setChecked(True)
                    d.confirmKey.setChecked(True)
                    d.refresh()
                    k = d.ticket
                    assert k > 0
                    msg("panelkey", k=k + 1, a=8)
                    msg("panelkey", k=k, a=9)
                    assert q.empty()
                    msg("panelkey", k=k, a=8)
                    msg("panelkey", k=k, a=8)
                    assert q.qsize() == 1
                    d.enabled.setChecked(False)
                else:
                    wizard.confirm.click()
                req = q.get_nowait()
                assert req["do"] == "app" and req["to"] == mode
                msg("ack", id=req["id"] + 99, ok=True)
                assert q.empty()
                msg("ack", id=req["id"], ok=True)
                r = q.get_nowait()
                assert r["do"] == "get"
                msg("state", app="dmm" if mode == "dmm" else "logger", view=mode)
                msg("ack", id=r["id"], ok=True)

            await begin_step("dmm")

            def voltage(mv, ac="DC"):
                msg("meter", pos=2, unit="mV", count=mv, num=True, dp=0, ac=ac)

            voltage(13000)
            assert not wizard.values
            await asyncio.sleep(0.27)
            voltage(5000, "AC")
            assert wizard.j.stage == "retry"
            await begin_step("dmm")
            await asyncio.sleep(0.27)
            await call("set_mode", mode="scope", fail=True)
            for x in (4998, 4999, 5000, 5001, 5002):
                voltage(x)
                await asyncio.sleep(0.025)
            snap = await call("board_status", session=sid)
            assert snap["phase"] == "ready" and snap["history"][0]["value"] == 5, (
                snap,
                wizard.values,
            )
            await call("board_step", fail=True, **common)
            common.update(after_step=1, point="TP2", reference=1, delta_min=-0.1, delta_max=0.1)
            await call("board_step", **common)
            await begin_step("dmm")
            await asyncio.sleep(0.27)
            for x in range(4518, 4523):
                voltage(x)
                await asyncio.sleep(0.025)
            assert wizard.j.steps[1]["result"] == "fail" and not wizard.j.steps[1]["delta_ok"]
            await call(
                "board_step",
                session=sid,
                after_step=2,
                point="TP3",
                metric="ripple_vpp",
                reason="Пульсации выхода",
                low=0,
                high=0.08,
                range_index=5,
            )
            await begin_step("scope")
            req = q.get_nowait()
            assert req["do"] == "ctl" and req["op"] == 5 and req["dc"] == 0 and req["r"] == 5
            ctl.update({k: v for k, v in req.items() if k in ctl})
            msg("ctl", id=req["id"], **ctl)
            assert wizard.j.stage == "setup"
            msg("ack", id=req["id"], ok=True)
            assert wizard.j.stage == "sampling"
            await asyncio.sleep(0.27)
            for n in range(5):
                m = next(demo(n))
                m.update(src="scope", coupling="ac", range=5, perVolt=800)
                w.accept(time.time(), m)
                await asyncio.sleep(0.025)
            snap = await call("board_status", session=sid)
            fid = snap["history"][2]["frame_id"]
            for i in range(90):
                w.accept(time.time(), next(demo(i)))
            assert (await call("read_scope", frame_id=fid))["frame_id"] == fid
            h = dict(steps=[1, 2], cause="Падение на разъёме", verify="Сравнить без нагрузки")
            await call(
                "board_finish",
                session=sid,
                after_step=3,
                hypotheses=[dict(h, steps=[8])],
                fail=True,
            )
            result = await call("board_finish", session=sid, after_step=3, hypotheses=[h])
            assert (
                result["phase"] == "complete"
                and "разъёме" in result["report"]
                and "-0.48" in result["report"]
            )
            wizard.erase()
            sid = (await call("board_start", **plan))["session"]
            await call(
                "board_step",
                session=sid,
                after_step=0,
                point="TP4",
                metric="mean_v",
                reason="Повтор",
                low=3,
                high=3.6,
            )
            wizard.confirm.click()
            req = q.get_nowait()
            b.control.setChecked(False)
            msg("ack", id=req["id"], ok=True)
            assert wizard.j.stage == "interrupted" and q.empty()
            w.link = None
            w.end()
            await call("status", fail=True)
            assert not b.control.isChecked()
            print(
                "PASS guided inspection and 26 MCP tools via stdio, scoped permissions, demo, frame IDs, graphs, CAN, USB ACK/readback, LCD, bulk, disconnect"
            )
    finally:
        w.link = None
        w.close()
        task.cancel()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as root:
        asyncio.run(run(root))
