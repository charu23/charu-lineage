# q09_product_type_profit_measure lineage report

**Source SQL:** `q09_product_type_profit_measure.sql`

## Overview
This document explains the data flow, node types, and business rules for the SQL query.

## Source tables
- SRC: lineitem
- SRC: nation
- SRC: orders
- SRC: part
- SRC: partsupp
- SRC: supplier

## Intermediate CTEs

## Business rules
- Final query joins tables using INNER JOIN from SRC: part, SRC: supplier, SRC: lineitem, SRC: partsupp, SRC: orders, SRC: nation. It selects nation, o_year, SUM(amount) AS sum_profit.

## Legend
Each node in the diagram is shaped and colored by its role in the data flow:

| Type | Shape | What it means |
|---|---|---|
| **Source** | cylinder `[( )]` (blue) | Existing table read by the query. May show `[filter]` annotations underneath when a WHERE predicate isolates it. |
| **CTE (intermediate)** | rounded `( )` (slate) | `WITH … AS (…)` block, lives only for this query. |
| **Target table** | double-bordered `[[ ]]` (green) | Written via `INSERT INTO` or `CREATE TABLE AS`. |
| **View** | parallelogram `[/ /]` (cyan) | Defined via `CREATE [OR REPLACE] VIEW`. |
| **Temp table** | hexagon `{{ }}` (amber) | Defined via `CREATE TEMP TABLE`. |

Edge labels show JOIN conditions when present. A node is **de-emphasized** (grey) when its CTE feeds at most one downstream consumer — it could often be inlined.

## Lineage diagram
The Mermaid source for this diagram is saved in `diagram.mmd`.
Copy the contents into https://mermaid.live to preview and export the lineage graph.

```mermaid
%%{init: {'flowchart': {'curve': 'linear'}}}%%
graph LR
  %% q09_product_type_profit_measure.sql
  subgraph sg_source ["Sources"]
    direction LR
    src_part[("SRC: part")]
    src_supplier[("SRC: supplier")]
    src_lineitem[("SRC: lineitem")]
    src_partsupp[("SRC: partsupp")]
    src_orders[("SRC: orders")]
    src_nation[("SRC: nation")]
  end
  subgraph sg_target ["Target tables"]
    direction LR
    final_result[["FINAL: result"]]
  end
  src_part --> final_result
  src_supplier --> final_result
  src_lineitem --> final_result
  src_partsupp --> final_result
  src_orders --> final_result
  src_nation --> final_result

  classDef source fill:#1E3A8A,stroke:#3B82F6,color:#DBEAFE;
  class src_part,src_supplier,src_lineitem,src_partsupp,src_orders,src_nation source;
  classDef target fill:#065F46,stroke:#3DDC97,color:#D1FAE5;
  class final_result target;
  classDef section fill:#16181D,stroke:#2A2D33,color:#8A8C93;
  class sg_source,sg_target section;
```
