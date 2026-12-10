-- Chạy một lần khi khởi tạo volume: role đọc-chỉ, database test, extension pgvector.
CREATE ROLE credit_reader LOGIN PASSWORD 'reader';
CREATE DATABASE credit_test;
CREATE EXTENSION IF NOT EXISTS vector;
\c credit_test
CREATE EXTENSION IF NOT EXISTS vector;
