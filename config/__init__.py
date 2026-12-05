"""Project package initialization.

Registers PyMySQL as MySQLdb so Django's MySQL backend works cleanly on Windows
without requiring native C build tools.
"""

import pymysql

pymysql.install_as_MySQLdb()
