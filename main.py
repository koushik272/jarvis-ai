"""
JarvisAI - Personal Desktop AI Assistant
Main execution entry point. Launches the PySide6 Desktop GUI
or provides a command-line interface when requested.
"""

from __future__ import annotations

import argparse
import logging
import sys

from app import __version__
from app.assistant import JarvisAssistant
from app.settings import AppConfig


def setup_logging(verbose: bool = False) -> None:
    """Configures clean application logging without secret exposure."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="[%(asctime)s] [%(levelname)s] [%(name)s]: %(message)s",
        datefmt="%H:%M:%S",
    )


def run_cli_mode(assistant: JarvisAssistant) -> None:
    """Runs Jarvis in text-only terminal mode (helpful for headless tests or servers)."""
    print(f"\n{'=' * 60}")
    print(f"  JARVIS - Personal AI Assistant v{__version__} (CLI Mode)")
    print(f"{'=' * 60}")
    print("Type your command or question. Type 'exit' or 'quit' to close.\n")

    while True:
        try:
            user_input = input(f"\n[{assistant.config.user_name}] > ").strip()
            if not user_input:
                continue

            response = assistant.process_message(user_input)
            print(f"\n[JARVIS] > {response.text}")

            if response.action == "exit":
                break
        except (KeyboardInterrupt, EOFError):
            print("\nShutting down Jarvis systems. Goodbye, Sir.")
            break

    assistant.shutdown()


def run_gui_mode(assistant: JarvisAssistant) -> int:
    """Launches the PySide6 modern desktop GUI."""
    from PySide6.QtWidgets import QApplication
    from app.ui import MainWindow, JARVIS_STYLESHEET

    app = QApplication.instance()
    if not app:
        app = QApplication(sys.argv)
    app.setStyleSheet(JARVIS_STYLESHEET)

    window = MainWindow(assistant=assistant)
    window.show()
    return app.exec()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="JARVIS - Personal AI Desktop Assistant inspired by Iron Man."
    )
    parser.add_argument(
        "--web",
        action="store_true",
        help="Launch the Web HUD localhost server on http://localhost:3000.",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=3000,
        help="Port to run the localhost web server on (default: 3000).",
    )
    parser.add_argument(
        "--cli",
        action="store_true",
        help="Run in command-line interface mode instead of desktop GUI.",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Enable detailed debug logs.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"JarvisAI v{__version__}",
    )

    args = parser.parse_args()
    setup_logging(args.verbose)

    config = AppConfig.load()
    assistant = JarvisAssistant(config=config)

    if args.web:
        from app.web_server import JarvisWebServer
        server = JarvisWebServer(port=args.port)
        server.start(open_browser=True)
        return 0

    if args.cli:
        run_cli_mode(assistant)
        return 0
    else:
        try:
            return run_gui_mode(assistant)
        except Exception as e:
            logging.error(f"GUI launch error: {e}. Falling back to CLI mode.")
            run_cli_mode(assistant)
            return 1


if __name__ == "__main__":
    sys.exit(main())
