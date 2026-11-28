import pandas as pd

df = pd.read_csv(
    "data/raw/dynamic_supply_chain_logistics_dataset.csv"
)

print("Rows:", len(df))
print("Columns:", len(df.columns))

print("Dates:", df["timestamp"].min(),
      "→", df["timestamp"].max())

print(df["iot_temperature"].describe())

print(df["risk_classification"].value_counts())