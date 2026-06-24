# q08_national_market_share lineage report

**Source SQL:** `q08_national_market_share.sql`

## Overview
This document explains the data flow, node types, and business rules for the SQL query.

## Source tables
- SRC: customer
- SRC: lineitem
- SRC: nation
- SRC: orders
- SRC: part
- SRC: region
- SRC: supplier

## Intermediate CTEs

## Business rules
- Final query joins tables using INNER JOIN from SRC: part, SRC: supplier, SRC: lineitem, SRC: orders, SRC: customer, SRC: nation, SRC: region. It selects o_year, SUM(CASE WHEN nation = 'BRAZIL' THEN volume ELSE 0 END) / SUM(volume) AS mkt_share.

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
  %% q08_national_market_share.sql
  subgraph sg_source ["Sources"]
    direction LR
    src_part[("SRC: part")]
    src_supplier[("SRC: supplier")]
    src_lineitem[("SRC: lineitem")]
    src_orders[("SRC: orders")]
    src_customer[("SRC: customer")]
    src_nation[("SRC: nation<br/>[c_nationkey = n1.n_nationkey]<br/>[n1.n_regionkey = r_regionkey]")]
    src_region[("SRC: region")]
  end
  subgraph sg_target ["Target tables"]
    direction LR
    final_result[["FINAL: result"]]
  end
  src_part --> final_result
  src_supplier --> final_result
  src_lineitem --> final_result
  src_orders --> final_result
  src_customer --> final_result
  src_nation --> final_result
  src_region --> final_result

  classDef source fill:#1E3A8A,stroke:#3B82F6,color:#DBEAFE;
  class src_part,src_supplier,src_lineitem,src_orders,src_customer,src_nation,src_region source;
  classDef target fill:#065F46,stroke:#3DDC97,color:#D1FAE5;
  class final_result target;
  classDef section fill:#16181D,stroke:#2A2D33,color:#8A8C93;
  class sg_source,sg_target section;
```
