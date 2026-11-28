"""Use PyMySQL (pure Python) as the MySQL driver when mysqlclient is not installed."""

try:
    import MySQLdb  # noqa: F401
except ImportError:
    try:
        import pymysql
    except ImportError:
        pass
    else:
        pymysql.version_info = (2, 2, 1, "final", 0)  # satisfy Django's version check
        pymysql.install_as_MySQLdb()
