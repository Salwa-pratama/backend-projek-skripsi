-- Database kedua untuk test integrasi (dipanggil sekali saat volume MySQL masih kosong).
CREATE DATABASE IF NOT EXISTS `pyjourney_test`
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

GRANT ALL PRIVILEGES ON `pyjourney_test`.* TO 'pyjourney'@'%';
FLUSH PRIVILEGES;
