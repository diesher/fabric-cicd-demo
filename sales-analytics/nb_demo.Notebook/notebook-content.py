# Fabric notebook source

# METADATA ********************

# META {
# META   "kernel_info": {
# META     "name": "synapse_pyspark"
# META   },
# META   "dependencies": {
# META     "lakehouse": {
# META       "default_lakehouse": "fc3330df-c861-4c4f-9cf9-750826451cd3",
# META       "default_lakehouse_name": "lh_demo",
# META       "default_lakehouse_workspace_id": "f3a806da-10c8-41f1-83a0-5f406168ae49",
# META       "known_lakehouses": [
# META         {
# META           "id": "fc3330df-c861-4c4f-9cf9-750826451cd3"
# META         }
# META       ]
# META     }
# META   }
# META }

# MARKDOWN ********************

# # nb_demo
# Writes a small `sales` table to the default lakehouse (`lh_demo`). The `sm_demo` Direct Lake semantic model and the `rpt_demo` paginated report read this table.

# CELL ********************

from pyspark.sql import Row

rows = [
    Row(region="North", product="Bikes", amount=1200.0, quantity=3),
    Row(region="North", product="Helmets", amount=150.0, quantity=5),
    Row(region="South", product="Bikes", amount=980.0, quantity=2),
    Row(region="South", product="Gloves", amount=75.5, quantity=7),
    Row(region="East", product="Bikes", amount=1430.0, quantity=4),
    Row(region="East", product="Helmets", amount=210.0, quantity=6),
    Row(region="West", product="Gloves", amount=99.9, quantity=9),
    Row(region="West", product="Bikes", amount=1105.0, quantity=3),
]

df = spark.createDataFrame(rows)
df.write.mode("overwrite").option("overwriteSchema", "true").format("delta").saveAsTable("dbo.sales")
display(spark.table("dbo.sales"))

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }
