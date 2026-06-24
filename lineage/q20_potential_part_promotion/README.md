# q20_potential_part_promotion lineage report

**Source SQL:** `q20_potential_part_promotion.sql`

## Overview
This document explains the data flow, node types, and business rules for the SQL query.

## Source tables
- SRC: lineitem
- SRC: nation
- SRC: part
- SRC: partsupp
- SRC: supplier

## Intermediate CTEs

## Business rules
- Final query joins tables using INNER JOIN from SRC: supplier, SRC: nation, SRC: partsupp, SRC: part, SRC: lineitem. It selects s_name, s_address.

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
  %% q20_potential_part_promotion.sql
  subgraph sg_source ["Sources"]
    direction LR
    src_supplier[("SRC: supplier")]
    src_nation[("SRC: nation")]
    src_partsupp[("SRC: partsupp")]
    src_part[("SRC: part")]
    src_lineitem[("SRC: lineitem")]
  end
  subgraph sg_target ["Target tables"]
    direction LR
    final_result[["FINAL: result"]]
  end
  src_supplier --> final_result
  src_nation --> final_result
  src_partsupp --> final_result
  src_part --> final_result
  src_lineitem --> final_result

  classDef source fill:#1E3A8A,stroke:#3B82F6,color:#DBEAFE;
  class src_supplier,src_nation,src_partsupp,src_part,src_lineitem source;
  classDef target fill:#065F46,stroke:#3DDC97,color:#D1FAE5;
  class final_result target;
  classDef section fill:#16181D,stroke:#2A2D33,color:#8A8C93;
  class sg_source,sg_target section;
```
