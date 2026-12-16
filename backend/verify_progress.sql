SELECT column_name, data_type
FROM information_schema.columns
WHERE table_name = 'documents'
AND column_name IN ('processing_progress', 'processing_step')
ORDER BY column_name;
