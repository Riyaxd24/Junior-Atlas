"""Central helpers for safe Discord interaction responses.

Discord requires an initial interaction response within three seconds.  Every
helper in this module is idempotent with respect to acknowledgement: it checks
``response.is_done()`` and never attempts to acknowledge the same interaction
twice.  Errors are logged with enough context to debug a failure without
leaking tokens or user content.
"""
from __future__ import annotations

import logging
from typing import Any

import discord

log = logging.getLogger("bot.interactions")


def _context(interaction: discord.Interaction) -> str:
    guild = getattr(interaction, "guild", None)
    channel = getattr(interaction, "channel", None)
    user = getattr(interaction, "user", None)
    return (
        f"guild={getattr(guild, 'id', None)} "
        f"channel={getattr(channel, 'id', None)} "
        f"user={getattr(user, 'id', None)} "
        f"interaction={getattr(interaction, 'id', None)}"
    )


def is_expired_interaction(error: BaseException | None) -> bool:
    seen: set[int] = set()
    current: BaseException | None = error
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        if isinstance(current, discord.NotFound) and getattr(current, "code", None) == 10062:
            return True
        current = (
            getattr(current, "original", None)
            or getattr(current, "__cause__", None)
            or getattr(current, "__context__", None)
        )
    return False


def _is_acknowledged(interaction: discord.Interaction) -> bool:
    try:
        return bool(interaction.response.is_done())
    except Exception:  # noqa: BLE001 - response test doubles and expired objects may raise arbitrary errors
        # A minimal fake interaction used in unit tests may not expose the full
        # response object; treat it as unacknowledged and let the operation run.
        return False


async def safe_defer(
    interaction: discord.Interaction,
    *,
    ephemeral: bool = True,
    thinking: bool = True,
) -> bool:
    """Acknowledge an interaction, tolerating an already-used response."""
    if _is_acknowledged(interaction):
        return True
    response = getattr(interaction, "response", None)
    defer = getattr(response, "defer", None)
    if defer is None:
        # Minimal fake interactions in unit tests only mock response.send_message.
        return True
    try:
        await defer(ephemeral=ephemeral, thinking=thinking)
        return True
    except TypeError:
        # Older discord.py signatures or test doubles without ``thinking``.
        try:
            await defer(ephemeral=ephemeral)
            return True
        except discord.NotFound as error:
            if is_expired_interaction(error):
                log.debug("interaction expired before defer %s", _context(interaction))
            else:
                log.warning("interaction defer fallback failed: Discord returned NotFound %s", _context(interaction))
            return False
        except discord.InteractionResponded:
            return True
        except discord.HTTPException:
            log.warning("interaction defer fallback failed due to Discord HTTP error %s", _context(interaction))
            return False
        except Exception:
            log.exception("interaction defer fallback failed %s", _context(interaction))
            return False
    except discord.NotFound as error:
        if is_expired_interaction(error):
            log.debug("interaction expired before defer %s", _context(interaction))
        else:
            log.warning("interaction defer failed: Discord returned NotFound %s", _context(interaction))
        return False
    except discord.InteractionResponded:
        return True
    except discord.HTTPException:
        log.warning("interaction defer failed due to Discord HTTP error %s", _context(interaction))
        return False
    except Exception:
        log.exception("unexpected interaction defer failure %s", _context(interaction))
        return False


async def safe_defer_context(ctx: Any, *, ephemeral: bool = False) -> bool:
    """Safely defer a hybrid command context when invoked via slash interaction."""
    interaction = getattr(ctx, "interaction", None)
    if interaction is None:
        return True
    return await safe_defer(interaction, ephemeral=ephemeral)


async def safe_send(
    interaction: discord.Interaction,
    *args: Any,
    ephemeral: bool = False,
    **kwargs: Any,
) -> bool:
    """Reply via the initial response or a follow-up as appropriate."""
    acknowledged = _is_acknowledged(interaction)
    send = interaction.followup.send if acknowledged else interaction.response.send_message
    try:
        await send(*args, **kwargs, ephemeral=ephemeral)
        return True
    except discord.NotFound as error:
        if is_expired_interaction(error):
            log.debug("interaction expired before reply %s", _context(interaction))
        else:
            log.warning("interaction reply failed: Discord returned NotFound %s", _context(interaction))
        return False
    except discord.InteractionResponded:
        # A race with another callback: retry as a follow-up exactly once.
        try:
            await interaction.followup.send(*args, **kwargs, ephemeral=ephemeral)
            return True
        except discord.NotFound as error:
            if is_expired_interaction(error):
                log.debug("interaction expired before follow-up retry %s", _context(interaction))
            else:
                log.warning("interaction follow-up retry failed: NotFound %s", _context(interaction))
            return False
        except discord.HTTPException:
            log.warning("interaction follow-up retry failed %s", _context(interaction))
            return False
    except discord.HTTPException:
        log.warning("interaction reply failed due to Discord HTTP error %s", _context(interaction))
        return False
    except Exception:
        log.exception("unexpected interaction reply failure %s", _context(interaction))
        return False


async def safe_edit(
    interaction: discord.Interaction,
    *,
    view: discord.ui.View | None = discord.utils.MISSING,
    embed: discord.Embed | None = discord.utils.MISSING,
    content: str | None = discord.utils.MISSING,
    **extra: Any,
) -> bool:
    """Edit the message an interaction belongs to, tolerating expired tokens."""
    payload: dict[str, Any] = dict(extra)
    if content is not discord.utils.MISSING:
        payload["content"] = content
    if embed is not discord.utils.MISSING:
        payload["embed"] = embed
    if view is not discord.utils.MISSING:
        payload["view"] = view

    acknowledged = _is_acknowledged(interaction)
    try:
        if acknowledged:
            await interaction.edit_original_response(**payload)
        else:
            await interaction.response.edit_message(**payload)
        return True
    except discord.InteractionResponded:
        try:
            await interaction.edit_original_response(**payload)
            return True
        except discord.NotFound as error:
            if is_expired_interaction(error):
                log.debug("interaction message expired before edit retry %s", _context(interaction))
            else:
                log.warning("interaction edit retry failed: NotFound %s", _context(interaction))
            return False
        except discord.HTTPException:
            log.warning("interaction edit retry failed %s", _context(interaction))
            return False
    except discord.NotFound as error:
        if is_expired_interaction(error):
            log.debug("interaction message expired before edit %s", _context(interaction))
        else:
            log.warning("interaction edit failed: NotFound %s", _context(interaction))
        return False
    except discord.HTTPException:
        log.warning("interaction edit failed due to Discord HTTP error %s", _context(interaction))
        return False
    except Exception:
        log.exception("unexpected interaction edit failure %s", _context(interaction))
        return False


async def safe_modal(interaction: discord.Interaction, modal: discord.ui.Modal) -> bool:
    try:
        await interaction.response.send_modal(modal)
        return True
    except discord.NotFound as error:
        if is_expired_interaction(error):
            log.debug("interaction expired before modal %s", _context(interaction))
        else:
            log.warning("interaction modal failed: NotFound %s", _context(interaction))
        return False
    except discord.InteractionResponded:
        return False
    except discord.HTTPException:
        log.warning("interaction modal failed %s", _context(interaction))
        return False
    except Exception:
        log.exception("unexpected interaction modal failure %s", _context(interaction))
        return False


class SafeView(discord.ui.View):
    """View base with centralized error handling and timeout cleanup."""

    def __init__(self, *, timeout: float | None = 180.0):
        super().__init__(timeout=timeout)
        self.message: discord.Message | None = None

    async def on_error(
        self,
        interaction: discord.Interaction,
        error: Exception,
        item: discord.ui.Item,
    ) -> None:
        if is_expired_interaction(error):
            log.debug(
                "UI interaction expired view=%s item=%s %s",
                type(self).__name__,
                getattr(item, "label", type(item).__name__),
                _context(interaction),
            )
            return
        log.exception(
            "UI callback failed view=%s item=%s %s",
            type(self).__name__,
            getattr(item, "label", type(item).__name__),
            _context(interaction),
        )
        await safe_send(
            interaction,
            content="Something went wrong with that interaction. Please try again.",
            ephemeral=True,
        )

    async def on_timeout(self) -> None:
        for child in self.children:
            child.disabled = True
        if self.message is not None:
            try:
                await self.message.edit(view=self)
            except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                pass
