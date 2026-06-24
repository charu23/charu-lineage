# q07_volume_shipping lineage report

**Source SQL:** `q07_volume_shipping.sql`

## Overview
This document explains the data flow, node types, and business rules for the SQL query.

## Source tables
- SRC: customer
- SRC: lineitem
- SRC: nation
- SRC: orders
- SRC: supplier

## Intermediate CTEs

## Business rules
- Final query joins tables using INNER JOIN from SRC: supplier, SRC: lineitem, SRC: orders, SRC: customer, SRC: nation. It selects supp_nation, cust_nation, l_year, SUM(volume) AS revenue.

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
  %% q07_volume_shipping.sql
  subgraph sg_source ["Sources"]
    direction LR
    src_supplier[("SRC: supplier")]
    src_lineitem[("SRC: lineitem")]
    src_orders[("SRC: orders")]
    src_customer[("SRC: customer")]
    src_nation[("SRC: nation<br/>[s_nationkey = n1.n_nationkey]<br/>[c_nationkey = n2.n_nationkey]")]
  end
  subgraph sg_target ["Target tables"]
    direction LR
    final_result[["FINAL: result"]]
  end
  src_supplier --> final_result
  src_lineitem --> final_result
  src_orders --> final_result
  src_customer --> final_result
  src_nation --> final_result

  classDef source fill:#1E3A8A,stroke:#3B82F6,color:#DBEAFE;
  class src_supplier,src_lineitem,src_orders,src_customer,src_nation source;
  classDef target fill:#065F46,stroke:#3DDC97,color:#D1FAE5;
  class final_result target;
  classDef section fill:#16181D,stroke:#2A2D33,color:#8A8C93;
  class sg_source,sg_target section;
```
