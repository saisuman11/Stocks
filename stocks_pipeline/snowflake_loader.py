from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd
import snowflake.connector
from snowflake.connector.pandas_tools import write_pandas


def _create_tables(cur: snowflake.connector.cursor.SnowflakeCursor) -> None:
    cur.execute(
        """
        create table if not exists OPTION_CHAIN_STAGING (
            CONTRACT_SYMBOL string,
            LAST_TRADE_DATE timestamp_ntz,
            STRIKE number(18,4),
            LAST_PRICE number(18,4),
            BID number(18,4),
            ASK number(18,4),
            CHANGE number(18,4),
            PERCENT_CHANGE number(18,4),
            VOLUME number,
            OPEN_INTEREST number,
            IMPLIED_VOLATILITY float,
            IN_THE_MONEY boolean,
            OPTION_TYPE string,
            EXPIRY date,
            SYMBOL string,
            SNAPSHOT_TS timestamp_ntz,
            LOAD_TS timestamp_ntz default current_timestamp()
        )
        """
    )

    cur.execute(
        """
        create table if not exists OPTION_CHAIN_FACT (
            CONTRACT_SYMBOL string,
            LAST_TRADE_DATE timestamp_ntz,
            STRIKE number(18,4),
            LAST_PRICE number(18,4),
            BID number(18,4),
            ASK number(18,4),
            CHANGE number(18,4),
            PERCENT_CHANGE number(18,4),
            VOLUME number,
            OPEN_INTEREST number,
            IMPLIED_VOLATILITY float,
            IN_THE_MONEY boolean,
            OPTION_TYPE string,
            EXPIRY date,
            SYMBOL string,
            SNAPSHOT_TS timestamp_ntz,
            UPDATED_AT timestamp_ntz default current_timestamp(),
            constraint UK_OPTION_FACT unique (CONTRACT_SYMBOL, SNAPSHOT_TS)
        )
        """
    )


def _merge_staging_to_fact(cur: snowflake.connector.cursor.SnowflakeCursor) -> None:
    cur.execute(
        """
        merge into OPTION_CHAIN_FACT as T
        using (
            select
                CONTRACT_SYMBOL,
                LAST_TRADE_DATE,
                STRIKE,
                LAST_PRICE,
                BID,
                ASK,
                CHANGE,
                PERCENT_CHANGE,
                VOLUME,
                OPEN_INTEREST,
                IMPLIED_VOLATILITY,
                IN_THE_MONEY,
                OPTION_TYPE,
                EXPIRY,
                SYMBOL,
                SNAPSHOT_TS
            from OPTION_CHAIN_STAGING
            qualify row_number() over (
                partition by CONTRACT_SYMBOL, SNAPSHOT_TS
                order by LOAD_TS desc
            ) = 1
        ) as S
        on T.CONTRACT_SYMBOL = S.CONTRACT_SYMBOL
        and T.SNAPSHOT_TS = S.SNAPSHOT_TS
        when matched then update set
            T.LAST_TRADE_DATE = S.LAST_TRADE_DATE,
            T.STRIKE = S.STRIKE,
            T.LAST_PRICE = S.LAST_PRICE,
            T.BID = S.BID,
            T.ASK = S.ASK,
            T.CHANGE = S.CHANGE,
            T.PERCENT_CHANGE = S.PERCENT_CHANGE,
            T.VOLUME = S.VOLUME,
            T.OPEN_INTEREST = S.OPEN_INTEREST,
            T.IMPLIED_VOLATILITY = S.IMPLIED_VOLATILITY,
            T.IN_THE_MONEY = S.IN_THE_MONEY,
            T.OPTION_TYPE = S.OPTION_TYPE,
            T.EXPIRY = S.EXPIRY,
            T.SYMBOL = S.SYMBOL,
            T.UPDATED_AT = current_timestamp()
        when not matched then insert (
            CONTRACT_SYMBOL,
            LAST_TRADE_DATE,
            STRIKE,
            LAST_PRICE,
            BID,
            ASK,
            CHANGE,
            PERCENT_CHANGE,
            VOLUME,
            OPEN_INTEREST,
            IMPLIED_VOLATILITY,
            IN_THE_MONEY,
            OPTION_TYPE,
            EXPIRY,
            SYMBOL,
            SNAPSHOT_TS,
            UPDATED_AT
        ) values (
            S.CONTRACT_SYMBOL,
            S.LAST_TRADE_DATE,
            S.STRIKE,
            S.LAST_PRICE,
            S.BID,
            S.ASK,
            S.CHANGE,
            S.PERCENT_CHANGE,
            S.VOLUME,
            S.OPEN_INTEREST,
            S.IMPLIED_VOLATILITY,
            S.IN_THE_MONEY,
            S.OPTION_TYPE,
            S.EXPIRY,
            S.SYMBOL,
            S.SNAPSHOT_TS,
            current_timestamp()
        )
        """
    )


def load_option_chain_csv(
    *,
    account: str,
    user: str,
    password: str,
    role: str,
    warehouse: str,
    database: str,
    schema: str,
    csv_path: Path,
) -> None:
    options_df = pd.read_csv(csv_path)
    rename_map = {
        "contractSymbol": "CONTRACT_SYMBOL",
        "lastTradeDate": "LAST_TRADE_DATE",
        "strike": "STRIKE",
        "lastPrice": "LAST_PRICE",
        "bid": "BID",
        "ask": "ASK",
        "change": "CHANGE",
        "percentChange": "PERCENT_CHANGE",
        "volume": "VOLUME",
        "openInterest": "OPEN_INTEREST",
        "impliedVolatility": "IMPLIED_VOLATILITY",
        "inTheMoney": "IN_THE_MONEY",
        "option_type": "OPTION_TYPE",
        "expiry": "EXPIRY",
        "symbol": "SYMBOL",
        "snapshot_ts": "SNAPSHOT_TS",
    }
    options_df = options_df.rename(columns=rename_map)

    connection = snowflake.connector.connect(
        account=account,
        user=user,
        password=password,
        role=role,
        warehouse=warehouse,
        database=database,
        schema=schema,
    )

    try:
        with connection.cursor() as cur:
            _create_tables(cur)

        success, nchunks, nrows, _ = write_pandas(
            conn=connection,
            df=options_df[list(rename_map.values())],
            table_name="OPTION_CHAIN_STAGING",
            auto_create_table=False,
            overwrite=False,
        )
        if not success:
            raise RuntimeError("write_pandas failed while loading OPTION_CHAIN_STAGING")
        print(f"Loaded {nrows} rows into OPTION_CHAIN_STAGING across {nchunks} chunk(s)")

        with connection.cursor() as cur:
            _merge_staging_to_fact(cur)
            print("MERGE completed from OPTION_CHAIN_STAGING to OPTION_CHAIN_FACT")
    finally:
        connection.close()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Load option chain CSV into Snowflake and MERGE into fact table")
    parser.add_argument("--account", required=True)
    parser.add_argument("--user", required=True)
    parser.add_argument("--password", required=True)
    parser.add_argument("--role", default="ACCOUNTADMIN")
    parser.add_argument("--warehouse", required=True)
    parser.add_argument("--database", required=True)
    parser.add_argument("--schema", required=True)
    parser.add_argument(
        "--csv-path",
        type=Path,
        default=Path("artifacts/datasets/option_chain_snapshots.csv"),
        help="Path to option chain snapshot CSV generated by the pipeline",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    load_option_chain_csv(
        account=args.account,
        user=args.user,
        password=args.password,
        role=args.role,
        warehouse=args.warehouse,
        database=args.database,
        schema=args.schema,
        csv_path=args.csv_path,
    )


if __name__ == "__main__":
    main()
