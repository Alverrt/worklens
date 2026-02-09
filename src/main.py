import asyncio
import logging
import os
import sys
from datetime import datetime
from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.markdown import Markdown
from rich import box

# Protocols
from src.interfaces import ScreenCapturer, ContentAnalyzer, DataStorage
# Implementations
from src.impl.mss_capture import MSSCapturer
from src.impl.openai_vlm import OpenAIVLM
from src.impl.json_storage import JSONLineStorage

# Load config
load_dotenv()

logger = logging.getLogger("worklens")
console = Console()


def _configure_logging() -> None:
    """Suppress default logging — we use Rich for terminal output."""
    level_name = os.getenv("LOG_LEVEL", "WARNING").upper()
    level = getattr(logging, level_name, logging.WARNING)
    logging.basicConfig(level=level, handlers=[logging.NullHandler()])


def _confidence_bar(confidence: float) -> Text:
    """Render a colored confidence bar like [████████░░] 82%."""
    filled = round(confidence * 10)
    empty = 10 - filled
    pct = round(confidence * 100)

    if pct >= 80:
        color = "green"
    elif pct >= 50:
        color = "yellow"
    else:
        color = "red"

    bar = Text()
    bar.append("█" * filled, style=color)
    bar.append("░" * empty, style="#505050")
    bar.append(f" {pct}%", style=f"bold {color}")
    return bar


def _render_work_log(log, cycle: int) -> Panel:
    """Build a rich Panel displaying a WorkLog entry."""
    # Header line
    ts = datetime.fromisoformat(log.timestamp).strftime("%H:%M:%S")

    # Main content table (no borders, compact)
    table = Table(show_header=False, box=None, padding=(0, 1), expand=True)
    table.add_column("key", style="bold cyan", width=14, no_wrap=True)
    table.add_column("value")

    table.add_row("Application", f"[bold bright_white]{log.application}[/]")
    table.add_row("Task", f"[bright_white]{log.task}[/]")

    if log.detail:
        table.add_row("Detail", f"[#b0b0b0]{log.detail}[/]")

    if log.project and log.project != "Unknown":
        table.add_row("Project", f"[bright_magenta]{log.project}[/]")

    if log.technologies:
        tech_tags = " ".join(
            f"[bold #e0e0e0 on #3a3a3a] {t} [/]" for t in log.technologies)
        table.add_row("Technologies", tech_tags)

    if log.context:
        # Truncate long context
        ctx = log.context if len(
            log.context) <= 160 else log.context[:157] + "..."
        table.add_row("Context", f"[italic #909090]{ctx}[/]")

    table.add_row("Confidence", _confidence_bar(log.confidence))

    # Notes section — the valuable insights
    if log.notes:
        table.add_row("", "")  # spacer
        for i, note in enumerate(log.notes):
            label = "Notes" if i == 0 else ""
            table.add_row(label, f"[bright_yellow]💡 {note}[/]")

    return Panel(
        table,
        title=f"[bold green]✔ WORK[/] [bright_white]#{cycle} · {ts}[/]",
        border_style="green",
        box=box.ROUNDED,
        padding=(0, 1),
    )


def _render_non_work(cycle: int) -> Panel:
    """Small panel for non-work entries."""
    ts = datetime.now().strftime("%H:%M:%S")
    return Panel(
        "[#b0b0b0]Activity classified as non-work — skipped[/]",
        title=f"[bold yellow]⊘ NON-WORK[/] [bright_white]#{cycle} · {ts}[/]",
        border_style="yellow",
        box=box.ROUNDED,
        padding=(0, 1),
    )


def _render_error(cycle: int, error: str) -> Panel:
    ts = datetime.now().strftime("%H:%M:%S")
    return Panel(
        f"[red]{error}[/]",
        title=f"[bold red]✘ ERROR[/] [bright_white]#{cycle} · {ts}[/]",
        border_style="red",
        box=box.ROUNDED,
        padding=(0, 1),
    )


def _render_stats(cycles: int, work: int, non_work: int, skipped: int, errors: int) -> Table:
    """Compact stats bar."""
    t = Table(box=box.SIMPLE_HEAVY, show_header=False, padding=(0, 2))
    t.add_column("label", style="bright_white")
    t.add_column("value", style="bold")
    t.add_row("Cycles", str(cycles))
    t.add_row("Work", f"[green]{work}[/]")
    t.add_row("Non-Work", f"[yellow]{non_work}[/]")
    t.add_row("Skipped", f"[#b0b0b0]{skipped}[/]")
    t.add_row(
        "Errors", f"[red]{errors}[/]" if errors else f"[#b0b0b0]{errors}[/]")
    return t


async def main_loop(
    capturer: ScreenCapturer,
    analyzer: ContentAnalyzer,
    storage: DataStorage,
):
    interval = int(os.getenv("INTERVAL", "5"))
    blocklist = os.getenv("BLOCKLIST", "")

    # Startup banner
    banner = Table(show_header=False, box=None, padding=(0, 1))
    banner.add_column(style="#b0b0b0")
    banner.add_column(style="bold bright_white")
    banner.add_row("Python", sys.version.split()[0])
    banner.add_row("Interval", f"{interval}s")
    banner.add_row(
        "Blocklist", f"{len(blocklist.split('|')) if blocklist else 0} entries")
    banner.add_row("Storage", "worklens.jsonl")

    console.print()
    console.print(
        Panel(
            banner,
            title="[bold blue]👁  WorkLens[/]",
            subtitle="[#b0b0b0]Ctrl+C to stop[/]",
            border_style="blue",
            box=box.DOUBLE,
            padding=(1, 2),
        )
    )
    console.print()

    # Session counters
    cycles = 0
    work_count = 0
    non_work_count = 0
    skip_count = 0
    error_count = 0
    session_logs: list = []  # Collect all WorkLogs for session summary

    try:
        while True:
            cycles += 1
            try:
                # 1. Capture
                title = capturer.get_active_window_title()
                image = capturer.capture()

                if not image:
                    skip_count += 1
                    console.print(
                        f"  [#b0b0b0]#{cycles} Skipped — blocked or ignored: {title}[/]")
                    await asyncio.sleep(interval)
                    continue

                # 2. Analyze (with spinner)
                with console.status(
                    f"[bold cyan]Analyzing[/] [#b0b0b0]{title}[/]",
                    spinner="dots",
                    spinner_style="cyan",
                ):
                    log = await analyzer.analyze(image)

                # 3. Display result
                if log:
                    work_count += 1
                    session_logs.append(log)
                    await storage.save(log)
                    console.print(_render_work_log(log, cycles))
                else:
                    non_work_count += 1
                    console.print(_render_non_work(cycles))

                await asyncio.sleep(interval)

            except asyncio.CancelledError:
                raise
            except Exception as e:
                error_count += 1
                console.print(_render_error(cycles, str(e)))
                await asyncio.sleep(interval)

    except (asyncio.CancelledError, KeyboardInterrupt):
        pass
    finally:
        console.print()

        # Stats panel
        console.print(
            Panel(
                _render_stats(cycles, work_count, non_work_count,
                              skip_count, error_count),
                title="[bold blue]Session Stats[/]",
                border_style="blue",
                box=box.ROUNDED,
            )
        )

        # AI-generated session summary
        if session_logs:
            console.print()
            with console.status(
                "[bold cyan]Generating session summary...[/]",
                spinner="dots",
                spinner_style="cyan",
            ):
                summary_text = await analyzer.summarize_session(session_logs)

            console.print(
                Panel(
                    Markdown(summary_text),
                    title="[bold blue]📋 Session Summary[/]",
                    border_style="blue",
                    box=box.DOUBLE,
                    padding=(1, 2),
                )
            )
        else:
            console.print()
            console.print(
                Panel(
                    "[#b0b0b0]No work activity recorded — nothing to summarize.[/]",
                    title="[bold blue]📋 Session Summary[/]",
                    border_style="blue",
                    box=box.ROUNDED,
                    padding=(0, 1),
                )
            )

        console.print()


def main():
    _configure_logging()

    # Dependency Injection Wiring
    blocklist = os.getenv("BLOCKLIST", "").split("|")
    api_key = os.getenv("OPENAI_API_KEY", "")
    base_url = os.getenv("OPENAI_BASE_URL", None)
    model = os.getenv("VLM_MODEL", "openai/gpt-4o")

    capturer = MSSCapturer(blocklist=blocklist)
    analyzer = OpenAIVLM(api_key=api_key, base_url=base_url, model=model)
    storage = JSONLineStorage()

    try:
        asyncio.run(main_loop(capturer, analyzer, storage))
    except KeyboardInterrupt:
        pass
    finally:
        capturer.close()
        sys.exit(0)


if __name__ == "__main__":
    main()
