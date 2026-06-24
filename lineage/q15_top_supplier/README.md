# q15_top_supplier lineage report

**Source SQL:** `q15_top_supplier.sql`

## Overview
This document explains the data flow, node types, and business rules for the SQL query.

## Source tables
- SRC: lineitem
- SRC: supplier

## Intermediate CTEs
- CTE: revenue

## Business rules
- CTE `revenue` reads from source tables from SRC: lineitem. It selects l_suppkey AS supplier_no, SUM(l_extendedprice * (1 - l_discount)) AS total_revenue. It also performs aggregation.
- Final query joins tables using INNER JOIN from SRC: supplier, CTE: revenue. It selects s_suppkey, s_name, s_address, s_phone, total_revenue.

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
  %% q15_top_supplier.sql
  subgraph sg_source ["Sources"]
    direction LR
    src_lineitem[("SRC: lineitem<br/>[l_shipdate >= CAST('1996-01-01' AS DATE)]<br/>[l_shipdate < CAST('1996-04-01' AS DATE)]")]
    src_supplier[("SRC: supplier<br/>[s_suppkey = supplier_no]<br/>[total_revenue = (SELECT MAX(total_revenue) FROM revenue)]")]
  end
  subgraph sg_cte ["Intermediate (CTEs)"]
    direction LR
    cte_revenue("CTE: revenue")
  end
  subgraph sg_target ["Target tables"]
    direction LR
    final_result[["FINAL: result"]]
  end
  src_lineitem --> cte_revenue
  src_supplier --> final_result
  cte_revenue --> final_result

  classDef source fill:#1E3A8A,stroke:#3B82F6,color:#DBEAFE;
  class src_lineitem,src_supplier source;
  classDef cte fill:#374151,stroke:#9CA3AF,color:#F3F4F6;
  class cte_revenue cte;
  classDef target fill:#065F46,stroke:#3DDC97,color:#D1FAE5;
  class final_result target;
  classDef section fill:#16181D,stroke:#2A2D33,color:#8A8C93;
  class sg_source,sg_cte,sg_target section;
```
