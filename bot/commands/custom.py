import discord
from discord import app_commands
from discord.ext import commands

from bot.core.interactions import safe_defer, safe_send
from bot.ui import error_embed, info_embed, success_embed


class Custom(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    group = app_commands.Group(name='custom', description='Create and use server custom commands')

    async def _prefix(self, guild_id: int) -> str:
        """Return the effective per-guild prefix, never the command_prefix callable."""
        config = await self.bot.guild_config.get(guild_id)
        return (config or {}).get('command_prefix') or self.bot.settings.command_prefix

    @group.command(name='set', description='Create or update a custom prefix command')
    @app_commands.guild_only()
    @app_commands.checks.has_permissions(manage_guild=True)
    async def set(self, i, name: str, response: str):
        if not await safe_defer(i, ephemeral=False):
            return
        clean = name.lower().strip().replace(' ', '-')[:64]
        prefix = await self._prefix(i.guild_id)
        if not clean or clean.startswith(('/', prefix)):
            return await safe_send(i, embed=error_embed('Invalid command name', 'Use a simple name such as `rules` or `socials`.'), ephemeral=True)
        await self.bot.custom_commands.set(i.guild_id, clean, response[:1900])
        await safe_send(i, embed=success_embed('Custom command saved', f'Use `{prefix}{clean}` to run it.'))

    @group.command(name='use', description='Run a saved custom command')
    @app_commands.guild_only()
    async def use(self, i, name: str):
        if not await safe_defer(i, ephemeral=False):
            return
        clean = name.lower().strip().replace(' ', '-')[:64]
        response = await self.bot.custom_commands.get(i.guild_id, clean)
        if not response:
            return await safe_send(i, embed=error_embed('Command not found', f'No custom command named `{clean}` exists.'), ephemeral=True)
        await safe_send(i, response[:1900], allowed_mentions=discord.AllowedMentions.none())

    @group.command(name='remove', description='Delete a custom prefix command')
    @app_commands.guild_only()
    @app_commands.checks.has_permissions(manage_guild=True)
    async def remove(self, i, name: str):
        if not await safe_defer(i, ephemeral=False):
            return
        clean = name.lower().strip().replace(' ', '-')[:64]
        prefix = await self._prefix(i.guild_id)
        await self.bot.custom_commands.remove(i.guild_id, clean)
        await safe_send(i, embed=success_embed('Custom command removed', f'`{prefix}{clean}` has been removed.'))

    @group.command(name='list', description='List saved custom commands')
    @app_commands.guild_only()
    async def list_commands(self, i):
        if not await safe_defer(i, ephemeral=True):
            return
        # Keep this read-only command intentionally lightweight; the service owns persistence.
        from sqlalchemy import select

        from bot.models import CustomCommand
        async with self.bot.db.session() as session:
            result = await session.execute(select(CustomCommand.name).where(CustomCommand.guild_id == i.guild_id).order_by(CustomCommand.name))
            names = list(result.scalars())
        prefix = await self._prefix(i.guild_id)
        embed = info_embed('Custom Commands', 'Saved custom prefix commands for this server.')
        if names:
            embed.description = '\n'.join(f'`{prefix}{name}`' for name in names[:50])
            embed.set_footer(text=f'{len(names)} command(s) configured')
        else:
            embed.description = 'No custom commands have been created yet.'
        await safe_send(i, embed=embed, ephemeral=True)


async def setup(bot):
    await bot.add_cog(Custom(bot))
