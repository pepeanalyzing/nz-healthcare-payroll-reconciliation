-- Check MySQL server version.
SELECT VERSION() AS mysql_version;

-- Check the authenticated user.
SELECT CURRENT_USER() AS connected_user;

-- List available databases.
SHOW DATABASES;

-- Check the selected database.
SELECT DATABASE() AS current_database;