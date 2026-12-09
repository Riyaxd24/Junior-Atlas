import discord
from discord import app_commands
from discord.ext import commands

from bot.core.interactions import safe_defer, safe_send
from bot.ui import info_embed, success_embed


class Security(commands.GroupCog,name='security'):
    def __init__(self,bot): self.bot=bot
    @app_commands.command(name='raid-status',description='Show recent join burst status')
    @app_commands.guild_only()
    @app_commands.checks.has_permissions(manage_guild=True)
    async def raid_status(self,interaction:discord.Interaction):
        if not await safe_defer(interaction, ephemeral=True):
            return
        count=await self.bot.antiraid.count(interaction.guild.id)
        await safe_send(interaction, embed=info_embed('Raid status', f'**{count}** recent joins are currently tracked.'), ephemeral=True)
    @app_commands.command(name='lockdown',description='Lock every text channel')
    @app_commands.guild_only()
    @app_commands.checks.has_permissions(administrator=True)
    async def lockdown(self,interaction:discord.Interaction):
        if not await safe_defer(interaction, ephemeral=True):
            return
        channels = list(interaction.guild.text_channels)
        changed = await self.bot.security_lockdown(interaction.guild.id, reason=f'Lockdown by {interaction.user}')
        await safe_send(interaction, embed=success_embed('Server locked', f'Locked **{changed}/{len(channels)}** text channels.'), ephemeral=True)
    @app_commands.command(name='unlockdown',description='Unlock every text channel')
    @app_commands.guild_only()
    @app_commands.checks.has_permissions(administrator=True)
    async def unlockdown(self,interaction:discord.Interaction):
        if not await safe_defer(interaction, ephemeral=True):
            return
        channels = list(interaction.guild.text_channels)
        changed = await self.bot.security_unlockdown(interaction.guild.id, reason=f'Unlockdown by {interaction.user}')
        await safe_send(interaction, embed=success_embed('Server unlocked', f'Unlocked **{changed}/{len(channels)}** text channels.'), ephemeral=True)
async def setup(bot): await bot.add_cog(Security(bot))
