-- TEST 1: Verify MySQL server version.
SELECT VERSION() AS mysql_version;

-- TEST 2: Verify authenticated MySQL user.
SELECT CURRENT_USER() AS connected_user;

-- TEST 3: List available databases.
SHOW DATABASES;

-- TEST 4: Verify selected database.
SELECT DATABASE() AS current_database;