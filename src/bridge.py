import psycopg
from .logger import logger
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, DownloadColumn, TransferSpeedColumn

class PostgresBridge:
    def __init__(self, src_url: str, dest_url: str):
        self.src_url = src_url
        self.dest_url = dest_url

    def test_connection(self, url: str) -> bool:
        """Test if the database connection is successful."""
        try:
            # Increased timeout to 20 seconds for slower networks
            with psycopg.connect(url, connect_timeout=20) as conn:
                return True
        except Exception as e:
            logger.error("Connection test failed", error=str(e))
            raise e

    def get_columns(self, url: str, table_name: str):
        """Fetch column names from a specific table, supporting schema.table format."""
        if "." in table_name:
            schema, table = table_name.split(".", 1)
        else:
            schema, table = "public", table_name

        with psycopg.connect(url) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT column_name
                    FROM information_schema.columns
                    WHERE table_schema = %s AND table_name = %s
                    ORDER BY ordinal_position
                """, (schema, table))
                return [row[0] for row in cur.fetchall()]

    def get_count(self, table_name: str, query_filter: str = None) -> int:
        """Get the number of rows that will be migrated."""
        query = f"SELECT count(*) FROM {table_name}"
        if query_filter:
            query += f" WHERE {query_filter}"

        with psycopg.connect(self.src_url) as conn:
            with conn.cursor() as cur:
                cur.execute(query)
                return cur.fetchone()[0]

    def get_sql_previews(self, src_table: str, dest_table: str, query_filter: str = None, columns: list[str] = None):
        """Generate the SQL strings for preview."""
        col_str = "*" if not columns else ", ".join(columns)
        dest_col_str = "" if not columns else f"({', '.join(columns)})"

        src_sql = f"COPY (SELECT {col_str} FROM {src_table}"
        if query_filter:
            src_sql += f" WHERE {query_filter}"
        src_sql += ") TO STDOUT"

        dest_sql = f"COPY {dest_table} {dest_col_str} FROM STDIN"
        return src_sql, dest_sql

    def migrate_table(self, src_table: str, dest_table: str, query_filter: str = None, columns: list[str] = None):
        """
        Migrate data from source table to destination table.
        :param src_table: Name of the source table
        :param dest_table: Name of the destination table
        :param query_filter: Optional SQL WHERE clause filter
        :param columns: List of columns to include
        """
        log = logger.bind(src_table=src_table, dest_table=dest_table)

        # If no columns specified, use all
        col_str = "*" if not columns else ", ".join(columns)
        dest_col_str = "" if not columns else f"({', '.join(columns)})"

        try:
            with psycopg.connect(self.src_url) as src_conn, \
                 psycopg.connect(self.dest_url) as dest_conn:

                # Get total count for progress bar
                count_query = f"SELECT count(*) FROM {src_table}"
                if query_filter:
                    count_query += f" WHERE {query_filter}"

                with src_conn.cursor() as cur:
                    cur.execute(count_query)
                    total_rows = cur.fetchone()[0]

                log.info("Total rows to migrate", count=total_rows)

                src_sql, dest_sql = self.get_sql_previews(src_table, dest_table, query_filter, columns)
                log.info("Migration SQL commands", src_sql=src_sql, dest_sql=dest_sql)

                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    BarColumn(),
                    TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
                    "•",
                    DownloadColumn(),
                    TransferSpeedColumn(),
                ) as progress:
                    task = progress.add_task(f"Migrating {src_table} -> {dest_table}...", total=total_rows)

                    with src_conn.cursor().copy(src_sql) as src_copy:
                        with dest_conn.cursor().copy(dest_sql) as dest_copy:
                            for data in src_copy:
                                dest_copy.write(data)
                                # Note: psycopg copy doesn't give row-by-row count easily in bytes mode
                                # but we can estimate or use text mode if needed.
                                # For now, we'll mark as complete when done.

                    progress.update(task, completed=total_rows)

                log.info("Migration completed successfully")
                return True

        except Exception as e:
            log.error("Migration failed", error=str(e))
            raise
