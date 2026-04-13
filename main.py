import requests
import threading
import time
import random
import os
import sys

# Fix Windows console encoding for block characters
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    os.environ["PYTHONIOENCODING"] = "utf-8"
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn

# ─── Constants ────────────────────────────────────────────────
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
MESSAGES_FILE = os.path.join(SCRIPT_DIR, "messages.txt")

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 Version/17.0 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/121.0",
]


def load_messages(path: str) -> list[str]:
    """Load messages from an external text file (one per line)."""
    if not os.path.isfile(path):
        return []
    with open(path, "r", encoding="utf-8") as f:
        return [line.strip() for line in f if line.strip()]


# ─── Core class ───────────────────────────────────────────────
class NGLSpammer:
    def __init__(self, username: str, messages: list[str]):
        self.username = username
        self.api_url = "https://ngl.link/api/submit"
        self.messages = messages
        self.lock = threading.Lock()

        # counters
        self.sent = 0
        self.ok = 0
        self.fail = 0

        # timing
        self.start = None
        self.last_req = 0
        self.delay_min = 3.0
        self.delay_max = 6.0

    # ── delay ──────────────────────────────────────────────
    def _delay(self):
        elapsed = time.time() - self.last_req
        if elapsed < self.delay_min:
            time.sleep(self.delay_min - elapsed)
        time.sleep(random.uniform(0.5, 1.5))
        self.last_req = time.time()

    # ── single request ─────────────────────────────────────
    def _send(self, msg: str, attempt: int = 1) -> tuple[bool, str]:
        if attempt > 3:
            return False, "max retries"

        self._delay()
        headers = {
            "User-Agent": random.choice(USER_AGENTS),
            "Accept": "application/json, text/plain, */*",
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
            "Origin": "https://ngl.link",
            "Referer": f"https://ngl.link/{self.username}",
            "X-Requested-With": "XMLHttpRequest",
        }
        payload = {
            "question": msg,
            "username": self.username,
            "deviceId": f"d_{random.randint(10**9, 10**10-1)}_{int(time.time())}",
            "gameSlug": "",
            "referrer": "",
        }

        try:
            r = requests.post(self.api_url, data=payload, headers=headers, timeout=10)
            with self.lock:
                self.sent += 1
                if r.status_code == 200:
                    try:
                        data = r.json()
                        if "questionId" in data:
                            self.ok += 1
                            return True, data["questionId"][:8]
                    except ValueError:
                        pass
                    self.ok += 1
                    return True, "ok"
                if r.status_code == 429:
                    self.fail += 1
                    self.delay_min += 1.0
                    time.sleep(2.0)
                    return self._send(msg, attempt + 1)
                self.fail += 1
                return False, f"HTTP {r.status_code}"
        except requests.RequestException:
            time.sleep(1.0)
            return self._send(msg, attempt + 1)
        except Exception as e:
            with self.lock:
                self.fail += 1
            return False, str(e)

    # ── run ────────────────────────────────────────────────
    def run(self, count: int, console: Console):
        self.start = time.time()
        self.last_req = time.time()

        with Progress(
            SpinnerColumn(style="cyan"),
            TextColumn("[bold white]{task.description}"),
            BarColumn(bar_width=30, style="dim white", complete_style="cyan", finished_style="green"),
            TextColumn("[cyan]{task.percentage:>3.0f}%"),
            console=console,
        ) as prog:
            task = prog.add_task("Sending", total=count)

            for _ in range(count):
                msg = random.choice(self.messages)
                ok, info = self._send(msg)
                prog.advance(task)

                tag = "[green]+[/green]" if ok else "[red]X[/red]"
                prog.console.print(f"  {tag} {info}")

        # results
        elapsed = time.time() - self.start
        rate = self.sent / elapsed if elapsed > 0 else 0
        pct = (self.ok / self.sent * 100) if self.sent else 0

        console.print()
        console.print(f"  [dim]Sent    :[/dim] [bold cyan]{self.sent}[/bold cyan]")
        console.print(f"  [dim]Success :[/dim] [bold green]{self.ok}[/bold green] [dim]({pct:.0f}%)[/dim]")
        console.print(f"  [dim]Failed  :[/dim] [bold red]{self.fail}[/bold red]")
        console.print(f"  [dim]Time    :[/dim] [cyan]{elapsed:.1f}s[/cyan]")
        console.print(f"  [dim]Speed   :[/dim] [cyan]{rate:.2f} req/s[/cyan]")
        console.print()

        if self.ok == count:
            console.print("[bold green]  + Perfect delivery - 100% success[/bold green]\n")
        elif self.ok > 0:
            console.print(f"[green]  + Delivered {self.ok}/{count} messages[/green]\n")
        else:
            console.print("[red]  X All messages failed[/red]\n")


BANNER = (
    " \u25d0 \u25d6  \u2584\u2584 \u2022 \u2584\u2584\u258c      .\u2584\u2584 \u00b7  \u2584\u2584\u2584\u00b7 \u2584\u2584\u2584\u00b7 \u2022 \u258c \u2584 \u00b7. \u2022 \u258c \u2584 \u00b7. \u2584\u2584\u2584 .\u2584\u2584\u2584\n"
    "\u2022\u2588\u258c\u2590\u2588\u2590\u2588 \u2580 \u25aa\u258c\u258c\u2022      \u2590\u2588 \u2580. \u2590\u2588 \u2584\u2588\u2590\u2588 \u2580\u2588 \u00b7\u258c\u258c\u2588 \u2590\u2588\u2588\u25aa\u00b7\u258c\u258c\u2588 \u2590\u2588\u2588\u25aa\u2580\u2584.\u2580\u00b7\u2580\u2584 \u2588\u00b7\n"
    "\u2590\u2588\u2590\u2590\u258c\u2584\u2588 \u2580\u2588\u2584\u258c\u258c\u25aa      \u2584\u2580\u2580\u2580\u2588\u2584 \u258c\u258c\u2580\u00b7\u2584\u2588\u2580\u2580\u2588 \u2590\u2588 \u258c\u2590\u258c\u2590\u2588\u00b7\u2590\u2588 \u258c\u2590\u258c\u2590\u2588\u00b7\u2590\u2580\u2580\u25aa\u2584\u2590\u2580\u2580\u2584\n"
    "\u258c\u258c\u2590\u2588\u258c\u2590\u2588\u2584\u25aa\u2590\u2588\u2590\u2588\u258c\u2590\u258c    \u2590\u2588\u2584\u25aa\u2590\u2588\u2590\u2588\u25aa\u00b7\u2022\u2590\u2588 \u25aa\u2590\u258c\u258c\u258c \u258c\u258c\u2590\u2588\u258c\u258c\u258c \u258c\u258c\u2590\u2588\u258c\u2590\u2588\u2584\u2584\u258c\u2590\u2588\u2022\u2588\u258c\n"
    "\u2580\u2580 \u2588\u25aa\u00b7\u2580\u2580\u2580\u2580 .\u2580\u2580\u2580      \u2580\u2580\u2580\u2580 .\u2580    \u2580  \u2580 \u2580\u2580  \u2588\u25aa\u2580\u2580\u2580\u2580\u2580  \u2588\u25aa\u2580\u2580\u2580 \u2580\u2580\u2580 .\u2580  \u2580"
)


def banner(console: Console):
    from rich.text import Text
    art = Text(BANNER, style="bold red")
    console.print(art)
    console.print(" [dim red]anonymous message sender[/dim red]\n")


def main():
    console = Console()
    console.print()
    banner(console)

    # load messages
    messages = load_messages(MESSAGES_FILE)
    if not messages:
        console.print(f"[red]  X No messages found in {MESSAGES_FILE}[/red]")
        console.print("[dim]    Add one message per line to messages.txt[/dim]\n")
        sys.exit(1)

    console.print(f"[dim]  {len(messages)} messages loaded from messages.txt[/dim]\n")

    # input
    username = console.input("[bold cyan]  > Target username : [/bold cyan]").strip()
    if not username:
        console.print("[red]  X Username cannot be empty[/red]\n")
        sys.exit(1)

    raw = console.input("[bold cyan]  > Messages to send [10]: [/bold cyan]").strip()
    count = int(raw) if raw.isdigit() and int(raw) > 0 else 10

    # confirm
    console.print()
    console.print(f"  [dim]Target  :[/dim] [bold white]{username}[/bold white]")
    console.print(f"  [dim]Count   :[/dim] [bold white]{count}[/bold white]")
    console.print(f"  [dim]Est time:[/dim] [bold white]~{count * 4}s[/bold white]")
    console.print()

    if console.input("[bold cyan]  > Confirm? (y/N): [/bold cyan]").strip().lower() != "y":
        console.print("[yellow]  Cancelled.[/yellow]\n")
        return

    console.print()

    # go
    spammer = NGLSpammer(username, messages)
    try:
        spammer.run(count, console)
    except KeyboardInterrupt:
        console.print("\n[yellow]  ! Interrupted[/yellow]\n")
    except Exception as e:
        console.print(f"[red] X Error: {e}[/red]\n")

if __name__ == "__main__":
    main()
