"""Tests for slow interaction deferral, expired interaction handling, and app error recovery."""
from __future__ import annotations

import asyncio
import logging
from types import SimpleNamespace
from unittest.mock import AsyncMock

import discord
import pytest
from discord import app_commands

from bot.commands.levels import Levels
from bot.core.app_errors import handle_app_command_error
from bot.core.interactions import safe_defer, safe_edit, safe_send


def _expired_error() -> discord.NotFound:
    return discord.NotFound(
        SimpleNamespace(status=404, reason="Not Found"),
        {"code": 10062, "message": "Unknown interaction"},
    )


class _FakeInteraction:
    """Minimal Discord interaction double that tracks deferral timing and replies."""

    def __init__(self, *, done: bool = False, guild_id: int = 1, user_id: int = 2) -> None:
        self._done = done
        self.events: list[str] = []
        self.id = 999
        self.guild = SimpleNamespace(id=guild_id, name="Test Guild")
        self.guild_id = guild_id
        self.channel = SimpleNamespace(id=10, mention="<#10>")
        self.user = SimpleNamespace(id=user_id, display_name="Tester", mention=f"<@{user_id}>")
        self.command = SimpleNamespace(name="xp-add", qualified_name="level xp-add")

        async def _defer(*, ephemeral: bool = False, thinking: bool = False) -> None:
            if self._done:
                raise discord.InteractionResponded(self)
            self._done = True
            self.events.append(f"defer:ephemeral={ephemeral}:thinking={thinking}")

        async def _send_message(*args, **kwargs) -> None:
            if self._done:
                raise discord.InteractionResponded(self)
            self._done = True
            self.events.append("response.send_message")

        async def _edit_message(*args, **kwargs) -> None:
            if self._done:
                raise discord.InteractionResponded(self)
            self._done = True
            self.events.append("response.edit_message")

        async def _followup_send(*args, **kwargs) -> None:
            self.events.append("followup.send")

        async def _edit_original(*args, **kwargs) -> None:
            self.events.append("edit_original_response")

        self.response = SimpleNamespace(
            is_done=lambda: self._done,
            defer=AsyncMock(side_effect=_defer),
            send_message=AsyncMock(side_effect=_send_message),
            edit_message=AsyncMock(side_effect=_edit_message),
        )
        self.followup = SimpleNamespace(send=AsyncMock(side_effect=_followup_send))
        self.edit_original_response = AsyncMock(side_effect=_edit_original)


@pytest.mark.asyncio
async def test_slow_command_defers_before_4s_service_call_and_responds_via_followup():
    interaction = _FakeInteraction(done=False)
    defer_was_done_before_work = False

    async def slow_modify_xp(guild_id: int, member_id: int, amount: int):
        nonlocal defer_was_done_before_work
        defer_was_done_before_work = interaction.response.is_done()
        interaction.events.append("service.start")
        await asyncio.sleep(4.0)
        interaction.events.append("service.end")
        return (False, 3, 50, 350)

    bot = SimpleNamespace(levels=SimpleNamespace(modify_xp=AsyncMock(side_effect=slow_modify_xp)))
    cog = Levels(bot)
    member = SimpleNamespace(id=42, mention="<@42>", display_name="Target")

    await Levels.xp_add.callback(cog, interaction, member, 250)

    assert defer_was_done_before_work is True
    assert interaction.events == [
        "defer:ephemeral=True:thinking=True",
        "service.start",
        "service.end",
        "followup.send",
    ]
    interaction.response.defer.assert_awaited_once_with(ephemeral=True, thinking=True)
    interaction.response.send_message.assert_not_awaited()
    interaction.followup.send.assert_awaited_once()
    assert interaction.followup.send.await_args.kwargs["ephemeral"] is True
    assert "250 XP" in interaction.followup.send.await_args.kwargs["embed"].description


@pytest.mark.asyncio
async def test_expired_interaction_handled_without_exceptions_in_helpers_and_commands(caplog):
    interaction = _FakeInteraction(done=False)
    interaction.response.defer = AsyncMock(side_effect=_expired_error())
    modify_xp = AsyncMock()
    cog = Levels(SimpleNamespace(levels=SimpleNamespace(modify_xp=modify_xp)))
    member = SimpleNamespace(id=42, mention="<@42>", display_name="Target")

    with caplog.at_level(logging.DEBUG, logger="bot.interactions"):
        await Levels.xp_add.callback(cog, interaction, member, 100)

    modify_xp.assert_not_awaited()
    interaction.followup.send.assert_not_awaited()
    assert "interaction expired before defer" in caplog.text

    # safe_send and safe_edit also absorb 10062 without raising.
    send_interaction = _FakeInteraction(done=True)
    send_interaction.followup.send = AsyncMock(side_effect=_expired_error())
    assert await safe_send(send_interaction, content="late", ephemeral=True) is False

    edit_interaction = _FakeInteraction(done=False)
    edit_interaction.response.edit_message = AsyncMock(side_effect=_expired_error())
    assert await safe_edit(edit_interaction, content="late") is False


@pytest.mark.asyncio
async def test_app_error_handler_ignores_expired_interaction_with_concise_log(caplog):
    interaction = _FakeInteraction(done=False)
    cmd = SimpleNamespace(name="xp-add", qualified_name="level xp-add")
    error = app_commands.CommandInvokeError(cmd, _expired_error())

    with caplog.at_level(logging.DEBUG, logger="bot.commands"):
        await handle_app_command_error(interaction, error)

    interaction.response.send_message.assert_not_awaited()
    interaction.followup.send.assert_not_awaited()
    assert "application interaction expired" in caplog.text
    assert "command=level xp-add" in caplog.text


@pytest.mark.asyncio
async def test_app_error_handler_uses_followup_when_response_already_done():
    interaction = _FakeInteraction(done=True)
    cmd = SimpleNamespace(name="xp-add", qualified_name="level xp-add")
    error = app_commands.CommandInvokeError(cmd, RuntimeError("db timeout"))

    await handle_app_command_error(interaction, error)

    interaction.response.send_message.assert_not_awaited()
    interaction.followup.send.assert_awaited_once()
    kwargs = interaction.followup.send.await_args.kwargs
    assert kwargs["ephemeral"] is True
    assert kwargs["embed"].title == "✕ Command failed"


@pytest.mark.asyncio
async def test_app_error_handler_never_raises_on_broken_interaction():
    class _BrokenInteraction:
        @property
        def guild(self):
            raise RuntimeError("broken guild")

        @property
        def user(self):
            raise RuntimeError("broken user")

        @property
        def command(self):
            return None

        @property
        def response(self):
            raise RuntimeError("broken response")

    cmd = SimpleNamespace(name="broken", qualified_name="broken")
    error = app_commands.CommandInvokeError(cmd, RuntimeError("boom"))

    # Must return cleanly without raising.
    await handle_app_command_error(_BrokenInteraction(), error)


@pytest.mark.asyncio
async def test_safe_defer_is_noop_when_minimal_test_double_lacks_defer():
    minimal = SimpleNamespace(response=SimpleNamespace(send_message=AsyncMock()))
    assert await safe_defer(minimal, ephemeral=True) is True


@pytest.mark.asyncio
async def test_safe_defer_retries_without_thinking_for_older_signatures():
    calls = []

    async def defer(*, ephemeral=False):
        calls.append(ephemeral)

    interaction = SimpleNamespace(
        response=SimpleNamespace(is_done=lambda: False, defer=defer),
    )

    assert await safe_defer(interaction, ephemeral=True) is True
    assert calls == [True]
