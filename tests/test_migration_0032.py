"""PostgreSQL regression tests for migration 0032 schema reconciliation."""
from __future__ import annotations

import importlib.util
import os
from pathlib import Path
from uuid import uuid4

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy.ext.asyncio import create_async_engine

MIGRATION_PATH = Path(__file__).parents[1] / "alembic/versions/0032_rpg_expansion.py"
SPEC = importlib.util.spec_from_file_location("migration_0032", MIGRATION_PATH)
MIGRATION = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MIGRATION)


def _create_pre_0032_schema(connection, bank_definition: str) -> None:
    bank_column = {
        "missing": "",
        "correct": ', bank INTEGER NOT NULL',
        "nullable": ', bank INTEGER DEFAULT 0',
        "widened": ', bank BIGINT NOT NULL DEFAULT 0',
    }[bank_definition]
    connection.exec_driver_sql(
        "CREATE TABLE economy ("
        "id SERIAL PRIMARY KEY, guild_id BIGINT NOT NULL, user_id BIGINT NOT NULL, "
        f"balance INTEGER NOT NULL, wallet INTEGER NOT NULL{bank_column})"
    )
    connection.exec_driver_sql(
        "CREATE TABLE rpg_items ("
        "id SERIAL PRIMARY KEY, guild_id BIGINT NOT NULL, name VARCHAR(100) NOT NULL, "
        "kind VARCHAR(32) NOT NULL, price INTEGER NOT NULL, rarity VARCHAR(20) NOT NULL, "
        "extra_metadata JSONB NOT NULL)"
    )
    connection.exec_driver_sql(
        "CREATE TABLE rpg_stats ("
        "guild_id BIGINT NOT NULL, user_id BIGINT NOT NULL, strength INTEGER NOT NULL, "
        "defense INTEGER NOT NULL, luck INTEGER NOT NULL, PRIMARY KEY (guild_id, user_id))"
    )


def _create_partial_0032_state(connection) -> None:
    connection.exec_driver_sql(
        "CREATE TABLE rpg_pets ("
        "id SERIAL PRIMARY KEY, guild_id BIGINT NOT NULL, user_id BIGINT NOT NULL, "
        "mob_id INTEGER NOT NULL, name VARCHAR(100), level INTEGER NOT NULL, "
        "xp INTEGER NOT NULL, rarity VARCHAR(20) NOT NULL, is_active BOOLEAN NOT NULL, "
        "caught_at TIMESTAMPTZ NOT NULL DEFAULT now(), extra_metadata JSONB NOT NULL)"
    )
    connection.exec_driver_sql(
        "CREATE INDEX ix_rpg_pets_guild_user ON rpg_pets (guild_id, user_id)"
    )
    connection.exec_driver_sql(
        "CREATE INDEX ix_rpg_pets_guild_mob ON rpg_pets (guild_id, mob_id)"
    )
    connection.exec_driver_sql(
        "CREATE TABLE rpg_mobs ("
        "id SERIAL PRIMARY KEY, name VARCHAR(100) NOT NULL UNIQUE, emoji VARCHAR(10) NOT NULL, "
        "rarity VARCHAR(20) NOT NULL, base_hp INTEGER NOT NULL, base_attack INTEGER NOT NULL, "
        "base_defense INTEGER NOT NULL, xp_reward INTEGER NOT NULL, loot_table JSONB NOT NULL, "
        "description TEXT NOT NULL, biome VARCHAR(50) NOT NULL)"
    )


def _run_upgrade(connection) -> None:
    context = MigrationContext.configure(connection)
    with Operations.context(context):
        MIGRATION.upgrade()


def _run_downgrade(connection) -> None:
    context = MigrationContext.configure(connection)
    with Operations.context(context):
        MIGRATION.downgrade()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "bank_definition", ["correct", "missing", "nullable", "widened"]
)
async def test_upgrade_preserves_existing_data_and_reconciles_schema(bank_definition: str):
    database_url = os.getenv("MIGRATION_TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("MIGRATION_TEST_DATABASE_URL is not configured")

    schema = f"test_migration_0032_{uuid4().hex}"
    engine = create_async_engine(database_url)
    try:
        async with engine.connect() as connection:
            async with connection.begin():
                await connection.exec_driver_sql(f'CREATE SCHEMA "{schema}"')
                await connection.exec_driver_sql(f'SET search_path TO "{schema}"')

            async with connection.begin():
                await connection.run_sync(_create_pre_0032_schema, bank_definition)
                if bank_definition == "correct":
                    await connection.exec_driver_sql(
                        "INSERT INTO economy (guild_id, user_id, balance, wallet, bank) "
                        "VALUES (1, 2, 100, 75, 900)"
                    )
                    expected_banks = [900]
                elif bank_definition == "nullable":
                    await connection.exec_driver_sql(
                        "INSERT INTO economy (guild_id, user_id, balance, wallet, bank) "
                        "VALUES (1, 2, 100, 75, 900), (1, 3, 50, 25, NULL)"
                    )
                    expected_banks = [900, 0]
                elif bank_definition == "widened":
                    await connection.exec_driver_sql(
                        "INSERT INTO economy (guild_id, user_id, balance, wallet, bank) "
                        "VALUES (1, 2, 100, 75, 3000000000)"
                    )
                    expected_banks = [3000000000]
                else:
                    await connection.exec_driver_sql(
                        "INSERT INTO economy (guild_id, user_id, balance, wallet) "
                        "VALUES (1, 2, 100, 75)"
                    )
                    expected_banks = [0]
                await connection.exec_driver_sql(
                    "INSERT INTO rpg_items (guild_id, name, kind, price, rarity, extra_metadata) "
                    "VALUES (1, 'Starter Pickaxe', 'gear', 0, 'common', '{}')"
                )
                await connection.exec_driver_sql(
                    "INSERT INTO rpg_stats (guild_id, user_id, strength, defense, luck) "
                    "VALUES (1, 2, 1, 1, 1)"
                )

                await connection.run_sync(_run_upgrade)

                bank_rows = (
                    await connection.exec_driver_sql(
                        "SELECT bank FROM economy ORDER BY user_id"
                    )
                ).scalars().all()
                assert bank_rows == expected_banks
                assert (
                    await connection.exec_driver_sql(
                        "SELECT balance, wallet FROM economy WHERE user_id = 2"
                    )
                ).one() == (100, 75)

                def inspect_schema(sync_connection):
                    inspector = sa.inspect(sync_connection)
                    table_names = set(inspector.get_table_names())
                    columns = {
                        table_name: inspector.get_columns(table_name)
                        for table_name in table_names
                    }
                    foreign_keys = {
                        table_name: inspector.get_foreign_keys(table_name)
                        for table_name in table_names
                    }
                    unique_constraints = {
                        table_name: inspector.get_unique_constraints(table_name)
                        for table_name in table_names
                    }
                    return table_names, columns, foreign_keys, unique_constraints

                table_names, columns, foreign_keys, unique_constraints = await connection.run_sync(
                    inspect_schema
                )
                bank_info = next(
                    column for column in columns["economy"]
                    if column["name"] == "bank"
                )
                assert isinstance(bank_info["type"], sa.BigInteger)
                assert bank_info["nullable"] is False
                assert bank_info["default"] is None

                item_rows = (
                    await connection.exec_driver_sql(
                        "SELECT mining_power, attack_bonus, defense_bonus, luck_bonus "
                        "FROM rpg_items WHERE name = 'Starter Pickaxe'"
                    )
                ).one()
                assert item_rows == (0, 0, 0, 0)
                item_columns = {
                    column["name"]: column
                    for column in columns["rpg_items"]
                }
                for name in ("mining_power", "attack_bonus", "defense_bonus", "luck_bonus"):
                    assert item_columns[name]["nullable"] is False
                    assert item_columns[name]["default"] is None

                for table_name, column_name in (
                    ("rpg_pets", "caught_at"),
                    ("rpg_battles", "created_at"),
                    ("rpg_quest_progress", "started_at"),
                    ("rpg_user_achievements", "unlocked_at"),
                    ("rpg_leaderboards", "updated_at"),
                    ("rpg_hunt_charm", "last_reset"),
                ):
                    timestamp = next(
                        column for column in columns[table_name]
                        if column["name"] == column_name
                    )
                    assert timestamp["nullable"] is False

                expected_tables = {
                    "rpg_pets", "rpg_mobs", "rpg_battles", "rpg_quests",
                    "rpg_quest_progress", "rpg_achievements", "rpg_user_achievements",
                    "rpg_leaderboards", "rpg_hunt_charm",
                }
                assert expected_tables <= table_names

                expected_foreign_keys = {
                    "rpg_pets": {("mob_id", "rpg_mobs", "id")},
                    "rpg_battles": {
                        ("challenger_pet_id", "rpg_pets", "id"),
                        ("opponent_pet_id", "rpg_pets", "id"),
                    },
                    "rpg_quest_progress": {("quest_id", "rpg_quests", "id")},
                    "rpg_user_achievements": {
                        ("achievement_id", "rpg_achievements", "id")
                    },
                    "rpg_hunt_charm": {("charm_id", "rpg_items", "id")},
                }
                for table_name, expected in expected_foreign_keys.items():
                    actual = {
                        (
                            foreign_key["constrained_columns"][0],
                            foreign_key["referred_table"],
                            foreign_key["referred_columns"][0],
                        )
                        for foreign_key in foreign_keys[table_name]
                    }
                    assert expected <= actual

                expected_unique_constraints = {
                    "rpg_quests": "ix_rpg_quests_guild_code",
                    "rpg_quest_progress": "ix_rpg_quest_progress_user_quest",
                    "rpg_achievements": "ix_rpg_achievements_guild_code",
                    "rpg_user_achievements": "ix_rpg_user_achievements_guild_user_ach",
                }
                for table_name, expected_name in expected_unique_constraints.items():
                    names = {
                        constraint["name"]
                        for constraint in unique_constraints[table_name]
                    }
                    assert expected_name in names

                await connection.run_sync(_run_downgrade)
                bank_after_downgrade = (
                    await connection.exec_driver_sql(
                        "SELECT bank FROM economy ORDER BY user_id"
                    )
                ).scalars().all()
                assert bank_after_downgrade == expected_banks
    finally:
        async with engine.begin() as connection:
            await connection.exec_driver_sql(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')
        await engine.dispose()


@pytest.mark.asyncio
async def test_upgrade_retries_when_earlier_0032_objects_already_exist():
    database_url = os.getenv("MIGRATION_TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("MIGRATION_TEST_DATABASE_URL is not configured")

    schema = f"test_migration_0032_retry_{uuid4().hex}"
    engine = create_async_engine(database_url)
    try:
        async with engine.connect() as connection:
            async with connection.begin():
                await connection.exec_driver_sql(f'CREATE SCHEMA "{schema}"')
                await connection.exec_driver_sql(f'SET search_path TO "{schema}"')

            async with connection.begin():
                await connection.run_sync(_create_pre_0032_schema, "correct")
                await connection.run_sync(_create_partial_0032_state)
                await connection.exec_driver_sql(
                    "INSERT INTO economy (guild_id, user_id, balance, wallet, bank) "
                    "VALUES (1, 2, 100, 75, 900)"
                )

                await connection.run_sync(_run_upgrade)
                await connection.run_sync(_run_upgrade)

                assert (
                    await connection.exec_driver_sql(
                        "SELECT bank FROM economy WHERE guild_id = 1 AND user_id = 2"
                    )
                ).scalar_one() == 900
                assert (
                    await connection.exec_driver_sql(
                        "SELECT count(*) FROM rpg_pets"
                    )
                ).scalar_one() == 0
    finally:
        async with engine.begin() as connection:
            await connection.exec_driver_sql(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')
        await engine.dispose()