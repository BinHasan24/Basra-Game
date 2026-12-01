"""The panels over the game and their buttons: which buttons each shows and where they lead.

A panel covers the table: the pause panel, a question before leaving a match, the rules,
the options, the history of finished matches.
While one is open the game clock stands still and the table cannot be clicked.

Panels and buttons are enums rather than strings, so a misspelt name is an error that
mypy finds instead of a button that silently does nothing. The rules of moving between
panels live here, without pygame, so they are tested without a window; the window only
draws them and carries out the commands.
"""

from __future__ import annotations

from enum import Enum


class Panel(Enum):
    """A panel over the game. The value is its title."""

    PAUSED = "Paused"
    RESTART = "Restart match?"
    LEAVE = "Leave match?"
    RULES = "How to play"
    OPTIONS = "Options"
    HISTORY = "Match history"


class Command(Enum):
    """A button. The value is its label."""

    PAUSE = "Pause"
    RESUME = "Resume"
    RESTART = "Restart"
    MAIN_MENU = "Main menu"
    RULES = "How to play"
    OPTIONS = "Options"
    QUIT = "Quit"
    RESTART_NOW = "Restart now"
    LEAVE_NOW = "Leave now"
    BACK = "Back"
    TRAY = "Tray"
    """Shows the next tray finish."""
    SOUND = "Sound"
    """Turns the card sounds on or off."""
    HISTORY = "History"
    NEWER = "Newer"
    OLDER = "Older"


START_SCREEN_COMMANDS: tuple[Command, ...] = (
    Command.HISTORY,
    Command.RULES,
    Command.OPTIONS,
    Command.QUIT,
)
"""The buttons along the bottom of the start screen."""
MATCH_COMMANDS: tuple[Command, ...] = (Command.PAUSE,)
"""The button on the table during a match."""
PANEL_COMMANDS: dict[Panel, tuple[Command, ...]] = {
    Panel.PAUSED: (
        Command.RESUME,
        Command.RESTART,
        Command.MAIN_MENU,
        Command.RULES,
        Command.OPTIONS,
        Command.QUIT,
    ),
    Panel.RESTART: (Command.RESTART_NOW, Command.BACK),
    Panel.LEAVE: (Command.LEAVE_NOW, Command.BACK),
    Panel.RULES: (Command.BACK,),
    Panel.OPTIONS: (Command.TRAY, Command.SOUND, Command.BACK),
    Panel.HISTORY: (Command.NEWER, Command.OLDER, Command.BACK),
}
"""The buttons of each panel, in the order they are drawn."""
OPENS: dict[Command, Panel] = {
    Command.PAUSE: Panel.PAUSED,
    Command.RESTART: Panel.RESTART,
    Command.MAIN_MENU: Panel.LEAVE,
    Command.RULES: Panel.RULES,
    Command.OPTIONS: Panel.OPTIONS,
}
"""The buttons that only open another panel. History also reads the scorebook first."""


def commands_for(panel: Panel | None, in_menu: bool) -> tuple[Command, ...]:
    """The buttons on the screen now.

    Args:
        panel: The open panel, or ``None``.
        in_menu: True on the start screen, False during a match.

    Returns:
        The buttons, in the order they are drawn.
    """
    if panel is not None:
        return PANEL_COMMANDS[panel]
    return START_SCREEN_COMMANDS if in_menu else MATCH_COMMANDS


def panel_after_back(panel: Panel, in_menu: bool) -> Panel | None:
    """Where Back (or Escape) leads from a panel.

    During a match, every panel was opened from the pause panel, so Back returns there, and
    Back on the pause panel goes back to the game. On the start screen Back closes the panel.

    Args:
        panel: The open panel.
        in_menu: True on the start screen, False during a match.

    Returns:
        The panel to show next, or ``None`` to close the panels.
    """
    if in_menu or panel is Panel.PAUSED:
        return None
    return Panel.PAUSED
