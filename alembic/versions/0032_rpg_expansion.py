"""Add RPG expansion: pets, equipment effects, bank, quests, and battle.

Revision ID: 0032_rpg_expansion
Revises: 0031_rpg_features
"""
import sqlalchemy as sa
from sqlalchemy import inspect
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0032_rpg_expansion"
down_revision = "0031_rpg_features"
branch_labels = None
depends_on = None


def _column_info(table_name, column_name):
    inspector = inspect(op.get_bind())
    return next(
        (column for column in inspector.get_columns(table_name) if column["name"] == column_name),
        None,
    )


def _migration_default(column):
    if column.default is None or callable(column.default.arg):
        return None
    value = column.default.arg
    if isinstance(column.type, (sa.JSON, postgresql.JSONB)) and isinstance(value, str):
        import json

        return json.loads(value)
    return value


def _ensure_declared_column(table_name, column):
    existing = _column_info(table_name, column.name)
    if existing is not None:
        expected_type = type(column.type)
        type_matches = isinstance(existing["type"], expected_type)
        if isinstance(column.type, sa.String):
            type_matches = type_matches and existing["type"].length == column.type.length
        if not type_matches:
            raise RuntimeError(
                f"Existing {table_name}.{column.name} has incompatible type "
                f"{existing['type']}; expected {column.type}."
            )
        if existing["nullable"] != column.nullable:
            if column.nullable:
                op.alter_column(
                    table_name,
                    column.name,
                    nullable=True,
                    existing_type=column.type,
                    existing_nullable=False,
                )
            else:
                default = _migration_default(column)
                if default is not None:
                    table = sa.table(table_name, sa.column(column.name, column.type))
                    op.get_bind().execute(
                        sa.update(table)
                        .where(table.c[column.name].is_(None))
                        .values({column.name: default})
                    )
                null_exists = op.get_bind().execute(
                    sa.text(
                        f'SELECT EXISTS (SELECT 1 FROM "{table_name}" '
                        f'WHERE "{column.name}" IS NULL)'
                    )
                ).scalar_one()
                if null_exists:
                    raise RuntimeError(
                        f"Cannot make {table_name}.{column.name} NOT NULL: "
                        "existing rows contain NULL and no migration default exists."
                    )
                op.alter_column(
                    table_name,
                    column.name,
                    nullable=False,
                    existing_type=column.type,
                    existing_nullable=True,
                )
        return

    has_rows = op.get_bind().execute(
        sa.text(f'SELECT EXISTS (SELECT 1 FROM "{table_name}")')
    ).scalar_one()
    default = _migration_default(column)
    if not column.nullable and has_rows and default is None and column.server_default is None:
        raise RuntimeError(
            f"Cannot add required {table_name}.{column.name} to a populated table "
            "without a safe migration default."
        )

    temporary_default = column.server_default
    added_nullable = not column.nullable and column.server_default is None
    op.add_column(
        table_name,
        sa.Column(
            column.name,
            column.type,
            nullable=True if added_nullable else column.nullable,
            server_default=temporary_default,
        ),
    )
    if not column.nullable:
        if default is not None:
            table = sa.table(table_name, sa.column(column.name, column.type))
            op.get_bind().execute(
                sa.update(table)
                .where(table.c[column.name].is_(None))
                .values({column.name: default})
            )
        if added_nullable:
            op.alter_column(
                table_name,
                column.name,
                nullable=False,
                existing_type=column.type,
                existing_nullable=True,
            )


def _ensure_index(name, table_name, columns, *, unique=False):
    inspector = inspect(op.get_bind())
    expected_columns = list(columns)
    for existing in inspector.get_indexes(table_name):
        if existing["name"] == name:
            if existing["column_names"] == expected_columns and existing["unique"] == unique:
                return
            raise RuntimeError(f"Index {name} exists with a different definition.")
        if existing["column_names"] == expected_columns and existing["unique"] == unique:
            return
    op.create_index(name, table_name, expected_columns, unique=unique)


def _ensure_unique_constraint(name, table_name, columns):
    inspector = inspect(op.get_bind())
    expected_columns = list(columns)
    for existing in inspector.get_unique_constraints(table_name):
        if existing["name"] == name and existing["column_names"] != expected_columns:
            raise RuntimeError(f"Unique constraint {name} exists with a different definition.")
        if existing["column_names"] == expected_columns:
            return
    for existing in inspector.get_indexes(table_name):
        if existing["name"] == name and (
            existing["column_names"] != expected_columns or not existing["unique"]
        ):
            raise RuntimeError(f"Index {name} exists with a different definition.")
        if existing["column_names"] == expected_columns and existing["unique"]:
            return
    op.create_unique_constraint(name, table_name, expected_columns)


def _ensure_foreign_key(name, table_name, referred_table, columns, referred_columns):
    inspector = inspect(op.get_bind())
    expected_columns = list(columns)
    expected_referred_columns = list(referred_columns)
    for existing in inspector.get_foreign_keys(table_name):
        matches = (
            existing["constrained_columns"] == expected_columns
            and existing["referred_table"] == referred_table
            and existing["referred_columns"] == expected_referred_columns
        )
        if existing["name"] == name and not matches:
            raise RuntimeError(f"Foreign key {name} exists with a different definition.")
        if matches:
            return
    op.create_foreign_key(
        name, table_name, referred_table, expected_columns, expected_referred_columns
    )


def _create_table_if_missing(table_name, *elements, **kwargs):
    inspector = inspect(op.get_bind())
    columns = [element for element in elements if isinstance(element, sa.Column)]
    if inspector.has_table(table_name):
        for column in columns:
            _ensure_declared_column(table_name, column)
    else:
        op.create_table(table_name, *elements, **kwargs)

    for column in columns:
        if column.index:
            _ensure_index(
                f"ix_{table_name}_{column.name}",
                table_name,
                [column.name],
                unique=bool(column.unique),
            )
        if column.unique:
            _ensure_unique_constraint(
                f"{table_name}_{column.name}_key", table_name, [column.name]
            )


def _ensure_integer_column(
    table_name,
    column_name,
    *,
    nullable,
    default=None,
    column_type=sa.Integer,
):
    target_type = column_type()
    column = _column_info(table_name, column_name)
    if column is None:
        op.add_column(
            table_name,
            sa.Column(
                column_name,
                target_type,
                nullable=True,
                server_default=str(default) if default is not None else None,
            ),
        )
        column = _column_info(table_name, column_name)

    narrower_or_incompatible = not isinstance(column["type"], column_type)
    if column_type is sa.Integer and isinstance(column["type"], sa.BigInteger):
        narrower_or_incompatible = True
    if narrower_or_incompatible:
        if column_type is sa.BigInteger:
            minimum, maximum = -9223372036854775808, 9223372036854775807
        else:
            minimum, maximum = -2147483648, 2147483647
        invalid_values = op.get_bind().execute(
            sa.text(
                f'SELECT EXISTS (SELECT 1 FROM "{table_name}" '
                f'WHERE "{column_name}" IS NOT NULL AND '
                f'("{column_name}"::numeric <> trunc("{column_name}"::numeric) '
                f'OR "{column_name}"::numeric < {minimum} '
                f'OR "{column_name}"::numeric > {maximum}))'
            )
        ).scalar_one()
        if invalid_values:
            raise ValueError(
                f"Cannot safely convert {table_name}.{column_name} to {target_type}; "
                "existing values are fractional or out of range."
            )
        op.alter_column(
            table_name,
            column_name,
            type_=target_type,
            existing_type=column["type"],
            postgresql_using=f'"{column_name}"::{target_type.compile(dialect=postgresql.dialect())}',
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
            existing_type=target_type,
            existing_nullable=column["nullable"],
        )
    elif not column["nullable"]:
        op.alter_column(
            table_name,
            column_name,
            nullable=True,
            existing_type=target_type,
            existing_nullable=False,
        )

    if column["default"] is not None:
        op.alter_column(
            table_name,
            column_name,
            server_default=None,
            existing_type=target_type,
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
    _create_table_if_missing(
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
    _ensure_index("ix_rpg_pets_guild_user", "rpg_pets", ["guild_id", "user_id"])
    _ensure_index("ix_rpg_pets_guild_mob", "rpg_pets", ["guild_id", "mob_id"])

    # Mob definitions (global catalog)
    _create_table_if_missing(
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
    _ensure_foreign_key(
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
    _ensure_integer_column(
        "economy", "bank", nullable=False, default=0, column_type=sa.BigInteger
    )

    # --- Equipment Slots on RPGStats ---
    _ensure_integer_column("rpg_stats", "equipped_pickaxe", nullable=True)
    _ensure_integer_column("rpg_stats", "equipped_sword", nullable=True)
    _ensure_integer_column("rpg_stats", "equipped_armor", nullable=True)
    _ensure_integer_column("rpg_stats", "equipped_charm", nullable=True)

    # --- Battle System ---
    _create_table_if_missing(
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
    _ensure_foreign_key(
        "fk_rpg_battles_challenger_pet_id",
        "rpg_battles",
        "rpg_pets",
        ["challenger_pet_id"],
        ["id"],
    )
    _ensure_foreign_key(
        "fk_rpg_battles_opponent_pet_id",
        "rpg_battles",
        "rpg_pets",
        ["opponent_pet_id"],
        ["id"],
    )

    # --- Quests ---
    _create_table_if_missing(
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
    _ensure_unique_constraint(
        "ix_rpg_quests_guild_code", "rpg_quests", ["guild_id", "code"]
    )

    _create_table_if_missing(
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
    _ensure_foreign_key(
        "fk_rpg_quest_progress_quest_id",
        "rpg_quest_progress",
        "rpg_quests",
        ["quest_id"],
        ["id"],
    )
    _ensure_unique_constraint(
        "ix_rpg_quest_progress_user_quest",
        "rpg_quest_progress",
        ["guild_id", "user_id", "quest_id"],
    )

    # --- RPG Achievements ---
    _create_table_if_missing(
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
    _ensure_unique_constraint(
        "ix_rpg_achievements_guild_code", "rpg_achievements", ["guild_id", "code"]
    )

    _create_table_if_missing(
        "rpg_user_achievements",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("guild_id", sa.BigInteger(), nullable=False, index=True),
        sa.Column("user_id", sa.BigInteger(), nullable=False, index=True),
        sa.Column("achievement_id", sa.Integer(), sa.ForeignKey("rpg_achievements.id"), nullable=False),
        sa.Column("unlocked_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    _ensure_foreign_key(
        "fk_rpg_user_achievements_achievement_id",
        "rpg_user_achievements",
        "rpg_achievements",
        ["achievement_id"],
        ["id"],
    )
    _ensure_unique_constraint(
        "ix_rpg_user_achievements_guild_user_ach",
        "rpg_user_achievements",
        ["guild_id", "user_id", "achievement_id"],
    )

    # --- Leaderboards (cached) ---
    _create_table_if_missing(
        "rpg_leaderboards",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("guild_id", sa.BigInteger(), nullable=False, index=True),
        sa.Column("category", sa.String(30), nullable=False),  # 'strength', 'luck', 'battle_wins', 'pets_caught', 'total_xp'
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("value", sa.Integer(), nullable=False),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    _ensure_index(
        "ix_rpg_leaderboards_guild_cat_rank",
        "rpg_leaderboards",
        ["guild_id", "category", "rank"],
    )

    # --- Hunt Charm / Cooldown tracking ---
    _create_table_if_missing(
        "rpg_hunt_charm",
        sa.Column("guild_id", sa.BigInteger(), primary_key=True),
        sa.Column("user_id", sa.BigInteger(), primary_key=True),
        sa.Column("charm_id", sa.Integer(), sa.ForeignKey("rpg_items.id"), nullable=True),
        sa.Column("charges", sa.Integer(), nullable=False, default=0),
        sa.Column("max_charges", sa.Integer(), nullable=False, default=75),
        sa.Column("last_reset", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    _ensure_foreign_key(
        "fk_rpg_hunt_charm_charm_id",
        "rpg_hunt_charm",
        "rpg_items",
        ["charm_id"],
        ["id"],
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
