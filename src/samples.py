SAMPLE_NAME = "q01_pricing_summary"

SAMPLE_SQL = """WITH customer_orders AS (
    SELECT
        c.c_cust_id,
        o.o_ord_key,
        o.o_ord_dt,
        o.o_ord_amt,
        l.l_part_key
    FROM cust_mstr AS c
    JOIN ord_hdr_dtl AS o
        ON c.c_cust_id = o.o_cust_key
    JOIN lineitm_fct AS l
        ON o.o_ord_key = l.l_ord_key
),
support_data AS (
    SELECT
        l.l_part_key AS supp_key,
        COUNT(*) AS support_count
    FROM lineitm_fct AS l
    GROUP BY l.l_part_key
)
SELECT
    co.c_cust_id,
    co.o_ord_key,
    co.o_ord_dt,
    co.o_ord_amt,
    sd.support_count
FROM customer_orders AS co
LEFT JOIN support_data AS sd
    ON sd.supp_key = co.l_part_key;
"""
