import sys

from bot_engine import BotEngine
from ui_panel import BotControlPanel


for stream_name in ("stdout", "stderr"):
    stream = getattr(sys, stream_name, None)
    if stream is not None and hasattr(stream, "reconfigure"):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def main():
    engine = BotEngine()
    app = BotControlPanel(engine)
    app.root.mainloop()


if __name__ == "__main__":
    main()
