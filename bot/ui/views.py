from __future__ import annotations

import discord

from bot.core.interactions import SafeView, safe_defer, safe_edit, safe_send


class EmbedPaginator(SafeView):
    def __init__(
        self,
        pages: list[discord.Embed],
        *,
        author_id: int,
        timeout: float = 180.0,
    ) -> None:
        super().__init__(timeout=timeout)
        if not pages:
            raise ValueError("EmbedPaginator requires at least one page")
        self.pages = pages
        self.author_id = author_id
        self.current = 0
        self._update_buttons()

    def _update_buttons(self) -> None:
        self.first_page.disabled = self.current == 0
        self.prev_page.disabled = self.current == 0
        self.next_page.disabled = self.current >= len(self.pages) - 1
        self.last_page.disabled = self.current >= len(self.pages) - 1
        self.page_indicator.label = f"{self.current + 1}/{len(self.pages)}"

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.author_id:
            await safe_send(
                interaction,
                "This paginator is not for you.",
                ephemeral=True,
            )
            return False
        return True

    async def _show_page(self, interaction: discord.Interaction) -> None:
        self._update_buttons()
        await safe_edit(interaction, embed=self.pages[self.current], view=self)

    @discord.ui.button(label="≪", style=discord.ButtonStyle.secondary)
    async def first_page(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        self.current = 0
        await self._show_page(interaction)

    @discord.ui.button(label="◀", style=discord.ButtonStyle.primary)
    async def prev_page(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        self.current = max(0, self.current - 1)
        await self._show_page(interaction)

    @discord.ui.button(label="1/1", style=discord.ButtonStyle.secondary, disabled=True)
    async def page_indicator(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        return None

    @discord.ui.button(label="▶", style=discord.ButtonStyle.primary)
    async def next_page(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        self.current = min(len(self.pages) - 1, self.current + 1)
        await self._show_page(interaction)

    @discord.ui.button(label="≫", style=discord.ButtonStyle.secondary)
    async def last_page(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        self.current = len(self.pages) - 1
        await self._show_page(interaction)


class ConfirmationView(SafeView):
    def __init__(self, author_id: int, *, timeout: float = 30.0) -> None:
        super().__init__(timeout=timeout)
        self.author_id = author_id
        self.confirmed: bool | None = None

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.author_id:
            await safe_send(
                interaction,
                "This confirmation is not for you.",
                ephemeral=True,
            )
            return False
        return True

    @discord.ui.button(label="Confirm", style=discord.ButtonStyle.danger)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        self.confirmed = True
        self.stop()
        await safe_defer(interaction, ephemeral=False, thinking=False)

    @discord.ui.button(label="Cancel", style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        self.confirmed = False
        self.stop()
        await safe_defer(interaction, ephemeral=False, thinking=False)
