use role ACCOUNTADMIN;
use warehouse STOCKS_LOAD_DATA;
use database STOCKS_DB;
use schema STOCKS_SCH;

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
);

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
);

-- Daily UPSERT (insert + update)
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
);
