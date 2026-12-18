"""Opt-in Chrome/Chromium checks against a real loopback ClaimFlow API."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import URLError
from urllib.request import urlopen

from playwright.sync_api import Page, expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def installed_browser() -> str | None:
    for name in ("chrome", "chromium", "msedge"):
        path = shutil.which(name)
        if path:
            return path
    possible = (
        Path(os.environ.get("ProgramFiles", "C:/Program Files"))
        / "Google/Chrome/Application/chrome.exe",
        Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)"))
        / "Microsoft/Edge/Application/msedge.exe",
    )
    return next((str(path) for path in possible if path.is_file()), None)


@contextmanager
def application(workspace: Path, port: int) -> Iterator[str]:
    env = os.environ.copy()
    env.pop("CLAIMFLOW_LLM_API_KEY", None)
    env.update(
        {
            "CLAIMFLOW_STATE_ROOT": str(workspace / "state"),
            "CLAIMFLOW_DATASET": str(ROOT / "synthetic_data/integrations.json"),
            "CLAIMFLOW_CORPUS": str(ROOT / "policies/corpus"),
            "CLAIMFLOW_MODE": "offline",
            "CLAIMFLOW_RETRIEVAL": "fixture",
            "CLAIMFLOW_MODEL_EXTRACTION": "false",
            "CLAIMFLOW_BIND": "127.0.0.1",
            "CLAIMFLOW_PORT": str(port),
            "CLAIMFLOW_MCP_TIMEOUT": "20",
        }
    )
    base = f"http://127.0.0.1:{port}"
    with (workspace / "api.log").open("a", encoding="utf-8") as log:
        with subprocess.Popen(
            [sys.executable, "-m", "app.api"],
            cwd=ROOT,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
        ) as process:
            try:
                deadline = time.monotonic() + 35
                while time.monotonic() < deadline:
                    if process.poll() is not None:
                        raise RuntimeError(f"API process stopped: {workspace / 'api.log'}")
                    try:
                        with urlopen(f"{base}/ready", timeout=1) as response:
                            if json.load(response)["status"] == "ready":
                                break
                    except (URLError, TimeoutError):
                        time.sleep(0.25)
                else:
                    raise RuntimeError(f"API readiness timed out: {workspace / 'api.log'}")
                yield base
            finally:
                if process.poll() is None:
                    process.terminate()
                    process.wait(timeout=15)


def open_scenario(page: Page, scenario: str, title: str) -> None:
    page.locator(f'[data-scenario="{scenario}"]').click()
    expect(page.locator("#request-status")).to_be_hidden(timeout=70_000)
    assert not page.locator("#error").is_visible(), (
        f"{scenario}: {page.locator('#error-message').text_content()}"
    )
    expect(page.locator("#case-title")).to_have_text(title)


def say(page: Page, text: str) -> None:
    page.locator("#message").fill(text)
    page.locator("#send-message").click()
    expect(page.locator("#request-status")).to_be_hidden(timeout=35_000)


def fit_viewport(page: Page) -> None:
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")


def verify_and_capture(workspace: Path, port: int, executable: str | None) -> dict[str, bytes]:
    errors: list[str] = []
    screenshots: dict[str, bytes] = {}
    require_no_error = True

    def bind_events(page: Page) -> None:
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on(
            "console",
            lambda message: (
                errors.append(message.text)
                if message.type == "error" and require_no_error
                else None
            ),
        )

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=executable, headless=True)
        desktop = browser.new_context(viewport={"width": 1440, "height": 900})
        page = desktop.new_page()
        bind_events(page)
        with application(workspace, port) as base:
            page.goto(base)
            expect(page.locator("#service-status")).to_contain_text("Serviço disponível")
            fit_viewport(page)
            open_scenario(page, "quarantine", "Solicitação de Vexa")
            expect(page.locator("#case-status")).to_have_text("Identificação pendente")
            page.locator("#tab-evidence").click()
            expect(page.locator("#panel-evidence")).to_contain_text("Em quarentena")
            expect(page.locator("#panel-evidence")).to_contain_text("Campos candidatos")
            expect(page.locator("#panel-evidence")).to_contain_text("Nenhum fato verificado")

            page.locator("#identify").click()
            expect(page.locator("#request-status")).to_be_hidden(timeout=45_000)
            expect(page.locator("#transcript")).to_contain_text("Falta comprovante de presença")
            expect(page.locator("#panel-evidence")).to_contain_text("Campos verificados")
            sessions = page.request.get(f"{base}/sessions").json()["sessions"]
            session_id = sessions[0]["session_id"]
            namespace = session_id.upper()
            fixture_url = f"{base}/fixtures/CF-DOC-VEXA-ATTEND.json"
            support = page.request.get(fixture_url).json()
            support.update(
                document_id=f"CF-DOC-{namespace}-SUPPORT",
                receipt_id=f"CF-RECEIPT-{namespace}",
                service_event_id=f"CF-SERVICE-{namespace}",
            )
            page.locator("#file").set_input_files(
                {
                    "name": "presenca.json",
                    "mimeType": "application/json",
                    "buffer": json.dumps(support).encode("utf-8"),
                }
            )
            page.locator("#upload").click()
            expect(page.locator("#case-status")).to_have_text("Aprovada", timeout=45_000)
            page.locator("#tab-overview").click()
            expect(page.locator("#panel-overview")).to_contain_text("112,80")
            page.locator("#tab-trace").click()
            expect(page.locator("#panel-trace")).to_contain_text("Gate de autorização")
            expect(page.locator("#panel-trace")).to_contain_text("Autorização emitida")
            screenshots["p6-desktop.png"] = page.screenshot()

            say(
                page,
                "Qual é a política de coparticipação de Canopy para ferramentas em 2032-09-11?",
            )
            expect(page.locator("#transcript")).to_contain_text("4.7%")
            expect(page.locator("#transcript")).to_contain_text("canopy_tool_copay")
            expect(page.locator("#case-status")).to_have_text("Aprovada")

            require_no_error = False
            page.locator("#file").set_input_files(
                {
                    "name": "malformado.json",
                    "mimeType": "application/json",
                    "buffer": b"{",
                }
            )
            with page.expect_response(
                lambda response: response.url.endswith("/documents")
            ) as rejection:
                page.locator("#upload").click()
            assert rejection.value.status == 422
            expect(page.locator("#error")).to_contain_text("objeto JSON")
            page.locator("#clear-error").click()
            page.locator("#cancel-upload").click()
            expect(page.locator("#case-status")).to_have_text("Aprovada")
            require_no_error = True

        with application(workspace, port) as base:
            page.reload()
            expect(page.locator("#case-status")).to_have_text("Aprovada", timeout=30_000)
            expect(page.locator("#transcript")).to_contain_text("4.7%")
            open_scenario(page, "review", "Solicitação de Welo")
            expect(page.locator("#case-status")).to_have_text("Em revisão")
            reference = (
                page.locator("#panel-overview").get_by_text("CF-REVIEW-", exact=False).inner_text()
            )
            say(page, "Qual é o protocolo da revisão?")
            expect(page.locator("#transcript")).to_contain_text(reference)

            open_scenario(page, "correction", "Solicitação de Vexa")
            expect(page.locator("#case-status")).to_have_text("Reavaliação pendente")
            expect(page.locator("#panel-overview")).to_contain_text("1 decisão obsoleta")
            expect(page.locator("#panel-overview")).to_contain_text("Nenhuma decisão vigente")
            expect(page.locator("#transcript")).to_contain_text("Resposta histórica")
            expect(page.locator("#transcript")).not_to_contain_text("112.80")

            mobile = browser.new_context(
                viewport={"width": 390, "height": 844},
                is_mobile=True,
                has_touch=True,
                device_scale_factor=1,
            )
            mobile_page = mobile.new_page()
            bind_events(mobile_page)
            mobile_page.goto(base)
            expect(mobile_page.locator("#service-status")).to_contain_text("Serviço disponível")
            assert mobile_page.request.get(f"{base}/sessions").json()["sessions"] == []
            assert mobile_page.request.get(f"{base}/sessions/{session_id}/trace").status == 404
            fit_viewport(mobile_page)
            open_scenario(mobile_page, "quarantine", "Solicitação de Vexa")
            expect(mobile_page.locator("#case-status")).to_have_text("Identificação pendente")
            expect(mobile_page.locator("#transcript")).to_contain_text("quarentena")
            fit_viewport(mobile_page)
            screenshots["p6-mobile.png"] = mobile_page.screenshot()
        browser.close()
    if errors:
        raise AssertionError(f"Browser errors: {errors}")
    return screenshots


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", default=installed_browser())
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--screenshots", type=Path, default=ROOT / "docs/screenshots")
    args = parser.parse_args()
    local = ROOT / ".local"
    local.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=local, prefix="p6-browser-") as temporary:
        workspace = Path(temporary)
        try:
            screenshots = verify_and_capture(workspace, args.port, args.browser)
        except Exception:
            log = workspace / "api.log"
            if log.exists():
                print(log.read_text(encoding="utf-8", errors="replace")[-6000:], file=sys.stderr)
            raise
    args.screenshots.mkdir(parents=True, exist_ok=True)
    for filename, image in screenshots.items():
        (args.screenshots / filename).write_bytes(image)
    print("Chromium desktop (1440×900) and mobile (390×844) passed.")
    print(
        "Quarantine, identification, upload, approval, gate, knowledge, recovery, restart, review and correction verified."
    )
    print("Browser contexts isolated and no unexpected console or page errors.")


if __name__ == "__main__":
    main()
