"""Add RPG expansion: pets, equipment effects, bank, quests, and battle.

Revision ID: 0032_rpg_expansion
Revises: 0031_rpg_features
"""
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0032_rpg_expansion"
down_revision = "0031_rpg_features"
branch_labels = None
depends_on = None


def _column_info(table_name, column_name):
    inspector = sa.inspect(op.get_bind())
    return next(
        (column for column in inspector.get_columns(table_name) if column["name"] == column_name),
        None,
    )


def _ensure_integer_column(table_name, column_name, *, nullable, default=None):
    column = _column_info(table_name, column_name)
    if column is None:
        op.add_column(
            table_name,
            sa.Column(
                column_name,
                sa.Integer(),
                nullable=True,
                server_default=str(default) if default is not None else None,
            ),
        )
        column = _column_info(table_name, column_name)

    if not isinstance(column["type"], sa.Integer) or isinstance(
        column["type"], (sa.SmallInteger, sa.BigInteger)
    ):
        invalid_values = op.get_bind().execute(
            sa.text(
                f'SELECT EXISTS (SELECT 1 FROM "{table_name}" '
                f'WHERE "{column_name}" IS NOT NULL AND '
                f'("{column_name}"::numeric <> trunc("{column_name}"::numeric) '
                f'OR "{column_name}"::numeric < -2147483648 '
                f'OR "{column_name}"::numeric > 2147483647))'
            )
        ).scalar_one()
        if invalid_values:
            raise ValueError(
                f"Cannot safely convert {table_name}.{column_name} to INTEGER; "
                "existing values are fractional or out of range."
            )
        op.alter_column(
            table_name,
            column_name,
            type_=sa.Integer(),
            existing_type=column["type"],
            postgresql_using=f'"{column_name}"::integer',
        )

    if not nullable:
        op.execute(
            sa.text(
                f'UPDATE "{table_name}" SET "{column_name}" = :default '
                f'WHERE "{column_name}" IS NULL'
            ).bindparams(default=default)
        )
        op.alter_column(
            table_name,
            column_name,
            nullable=False,
            existing_type=sa.Integer(),
            existing_nullable=column["nullable"],
        )
    elif not column["nullable"]:
        op.alter_column(
            table_name,
            column_name,
            nullable=True,
            existing_type=sa.Integer(),
            existing_nullable=False,
        )

    if column["default"] is not None:
        op.alter_column(
            table_name,
            column_name,
            server_default=None,
            existing_type=sa.Integer(),
        )


def _ensure_string_column(table_name, column_name, *, length, nullable):
    column = _column_info(table_name, column_name)
    if column is None:
        op.add_column(
            table_name,
            sa.Column(column_name, sa.String(length), nullable=nullable),
        )
        return

    if not isinstance(column["type"], sa.String) or column["type"].length != length:
        too_long_values = op.get_bind().execute(
            sa.text(
                f'SELECT EXISTS (SELECT 1 FROM "{table_name}" '
                f'WHERE "{column_name}" IS NOT NULL '
                f'AND char_length("{column_name}"::text) > :length)'
            ).bindparams(length=length)
        ).scalar_one()
        if too_long_values:
            raise ValueError(
                f"Cannot safely convert {table_name}.{column_name} to "
                f"VARCHAR({length}); existing values exceed that length."
            )
        op.alter_column(
            table_name,
            column_name,
            type_=sa.String(length),
            existing_type=column["type"],
            postgresql_using=f'"{column_name}"::varchar({length})',
        )
    if column["nullable"] != nullable:
        op.alter_column(
            table_name,
            column_name,
            nullable=nullable,
            existing_type=sa.String(length),
            existing_nullable=column["nullable"],
        )
    if column["default"] is not None:
        op.alter_column(
            table_name,
            column_name,
            server_default=None,
            existing_type=sa.String(length),
        )


def upgrade():
    # --- Pets/Mob Collection ---
    op.create_table(
        "rpg_pets",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("guild_id", sa.BigInteger(), nullable=False, index=True),
        sa.Column("user_id", sa.BigInteger(), nullable=False, index=True),
        sa.Column("mob_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(100), nullable=True),
        sa.Column("level", sa.Integer(), nullable=False, default=1),
        sa.Column("xp", sa.Integer(), nullable=False, default=0),
        sa.Column("rarity", sa.String(20), nullable=False, default="common"),
        sa.Column("is_active", sa.Boolean(), nullable=False, default=False),
        sa.Column("caught_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("extra_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False, default="{}"),
    )
    op.create_index("ix_rpg_pets_guild_user", "rpg_pets", ["guild_id", "user_id"])
    op.create_index("ix_rpg_pets_guild_mob", "rpg_pets", ["guild_id", "mob_id"])

    # Mob definitions (global catalog)
    op.create_table(
        "rpg_mobs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(100), nullable=False, unique=True),
        sa.Column("emoji", sa.String(10), nullable=False),
        sa.Column("rarity", sa.String(20), nullable=False),
        sa.Column("base_hp", sa.Integer(), nullable=False, default=100),
        sa.Column("base_attack", sa.Integer(), nullable=False, default=10),
        sa.Column("base_defense", sa.Integer(), nullable=False, default=5),
        sa.Column("xp_reward", sa.Integer(), nullable=False, default=50),
        sa.Column("loot_table", postgresql.JSONB(astext_type=sa.Text()), nullable=False, default="{}"),
        sa.Column("description", sa.Text(), nullable=False, default=""),
        sa.Column("biome", sa.String(50), nullable=False, default="overworld"),
    )
    op.create_foreign_key(
        "fk_rpg_pets_mob_id_rpg_mobs",
        "rpg_pets",
        "rpg_mobs",
        ["mob_id"],
        ["id"],
    )

    # --- Equipment with Effects ---
    _ensure_string_column("rpg_items", "slot", length=20, nullable=True)
    _ensure_integer_column("rpg_items", "mining_power", nullable=False, default=0)
    _ensure_integer_column("rpg_items", "attack_bonus", nullable=False, default=0)
    _ensure_integer_column("rpg_items", "defense_bonus", nullable=False, default=0)
    _ensure_integer_column("rpg_items", "luck_bonus", nullable=False, default=0)
    _ensure_integer_column("rpg_items", "durability", nullable=True)
    _ensure_integer_column("rpg_items", "max_durability", nullable=True)

    # --- Bank System ---
    _ensure_integer_column("economy", "bank", nullable=False, default=0)

    # --- Equipment Slots on RPGStats ---
    _ensure_integer_column("rpg_stats", "equipped_pickaxe", nullable=True)
    _ensure_integer_column("rpg_stats", "equipped_sword", nullable=True)
    _ensure_integer_column("rpg_stats", "equipped_armor", nullable=True)
    _ensure_integer_column("rpg_stats", "equipped_charm", nullable=True)

    # --- Battle System ---
    op.create_table(
        "rpg_battles",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("guild_id", sa.BigInteger(), nullable=False, index=True),
        sa.Column("challenger_id", sa.BigInteger(), nullable=False),
        sa.Column("opponent_id", sa.BigInteger(), nullable=False),
        sa.Column("challenger_pet_id", sa.Integer(), sa.ForeignKey("rpg_pets.id"), nullable=True),
        sa.Column("opponent_pet_id", sa.Integer(), sa.ForeignKey("rpg_pets.id"), nullable=True),
        sa.Column("state", sa.String(20), nullable=False, default="pending"),  # pending, active, finished
        sa.Column("turn", sa.String(20), nullable=True),  # 'challenger' or 'opponent'
        sa.Column("winner_id", sa.BigInteger(), nullable=True),
        sa.Column("log", postgresql.JSONB(astext_type=sa.Text()), nullable=False, default="[]"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
    )

    # --- Quests ---
    op.create_table(
        "rpg_quests",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("guild_id", sa.BigInteger(), nullable=False, index=True),
        sa.Column("code", sa.String(50), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("type", sa.String(30), nullable=False),  # 'daily', 'weekly', 'main', 'side'
        sa.Column("objective_type", sa.String(30), nullable=False),  # 'mine', 'hunt', 'crate', 'battle', 'collect'
        sa.Column("objective_target", sa.String(50), nullable=True),  # item name or mob name
        sa.Column("objective_count", sa.Integer(), nullable=False, default=1),
        sa.Column("reward_xp", sa.Integer(), nullable=False, default=100),
        sa.Column("reward_coins", sa.Integer(), nullable=False, default=500),
        sa.Column("reward_items", postgresql.JSONB(astext_type=sa.Text()), nullable=False, default="{}"),
        sa.Column("reset_cron", sa.String(50), nullable=True),  # e.g., "0 0 * * *" for daily
    )
    op.create_unique_constraint(
        "ix_rpg_quests_guild_code", "rpg_quests", ["guild_id", "code"]
    )

    op.create_table(
        "rpg_quest_progress",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("guild_id", sa.BigInteger(), nullable=False, index=True),
        sa.Column("user_id", sa.BigInteger(), nullable=False, index=True),
        sa.Column("quest_id", sa.Integer(), sa.ForeignKey("rpg_quests.id"), nullable=False),
        sa.Column("progress", sa.Integer(), nullable=False, default=0),
        sa.Column("completed", sa.Boolean(), nullable=False, default=False),
        sa.Column("claimed", sa.Boolean(), nullable=False, default=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_unique_constraint(
        "ix_rpg_quest_progress_user_quest",
        "rpg_quest_progress",
        ["guild_id", "user_id", "quest_id"],
    )

    # --- RPG Achievements ---
    op.create_table(
        "rpg_achievements",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("guild_id", sa.BigInteger(), nullable=False, index=True),
        sa.Column("code", sa.String(50), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("category", sa.String(30), nullable=False),  # 'mining', 'hunting', 'battle', 'collection', 'economy'
        sa.Column("requirement_type", sa.String(30), nullable=False),
        sa.Column("requirement_target", sa.String(50), nullable=True),
        sa.Column("requirement_count", sa.Integer(), nullable=False, default=1),
        sa.Column("reward_xp", sa.Integer(), nullable=False, default=500),
        sa.Column("reward_coins", sa.Integer(), nullable=False, default=2000),
        sa.Column("reward_items", postgresql.JSONB(astext_type=sa.Text()), nullable=False, default="{}"),
        sa.Column("icon_emoji", sa.String(10), nullable=False, default="🏆"),
    )
    op.create_unique_constraint(
        "ix_rpg_achievements_guild_code", "rpg_achievements", ["guild_id", "code"]
    )

    op.create_table(
        "rpg_user_achievements",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("guild_id", sa.BigInteger(), nullable=False, index=True),
        sa.Column("user_id", sa.BigInteger(), nullable=False, index=True),
        sa.Column("achievement_id", sa.Integer(), sa.ForeignKey("rpg_achievements.id"), nullable=False),
        sa.Column("unlocked_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_unique_constraint(
        "ix_rpg_user_achievements_guild_user_ach",
        "rpg_user_achievements",
        ["guild_id", "user_id", "achievement_id"],
    )

    # --- Leaderboards (cached) ---
    op.create_table(
        "rpg_leaderboards",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("guild_id", sa.BigInteger(), nullable=False, index=True),
        sa.Column("category", sa.String(30), nullable=False),  # 'strength', 'luck', 'battle_wins', 'pets_caught', 'total_xp'
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("value", sa.Integer(), nullable=False),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index("ix_rpg_leaderboards_guild_cat_rank", "rpg_leaderboards", ["guild_id", "category", "rank"])

    # --- Hunt Charm / Cooldown tracking ---
    op.create_table(
        "rpg_hunt_charm",
        sa.Column("guild_id", sa.BigInteger(), primary_key=True),
        sa.Column("user_id", sa.BigInteger(), primary_key=True),
        sa.Column("charm_id", sa.Integer(), sa.ForeignKey("rpg_items.id"), nullable=True),
        sa.Column("charges", sa.Integer(), nullable=False, default=0),
        sa.Column("max_charges", sa.Integer(), nullable=False, default=75),
        sa.Column("last_reset", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )


def downgrade():
    op.drop_table("rpg_hunt_charm")
    op.drop_table("rpg_leaderboards")
    op.drop_table("rpg_user_achievements")
    op.drop_table("rpg_achievements")
    op.drop_table("rpg_quest_progress")
    op.drop_table("rpg_quests")
    op.drop_table("rpg_battles")
    op.drop_column("rpg_stats", "equipped_charm")
    op.drop_column("rpg_stats", "equipped_armor")
    op.drop_column("rpg_stats", "equipped_sword")
    op.drop_column("rpg_stats", "equipped_pickaxe")
    op.drop_column("rpg_items", "max_durability")
    op.drop_column("rpg_items", "durability")
    op.drop_column("rpg_items", "luck_bonus")
    op.drop_column("rpg_items", "defense_bonus")
    op.drop_column("rpg_items", "attack_bonus")
    op.drop_column("rpg_items", "mining_power")
    op.drop_column("rpg_items", "slot")
    op.drop_table("rpg_pets")
    op.drop_table("rpg_mobs")
