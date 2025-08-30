-- Connect to library_management database
\c library_management;

-- CREATE INDEXS

-- Create indexes for better performance
CREATE INDEX idx_books_author_id ON books(author_id);
CREATE INDEX idx_books_category_id ON books(category_id);
CREATE INDEX idx_books_isbn ON books(isbn);
CREATE INDEX idx_books_title ON books(title);
CREATE INDEX idx_members_email ON members(email);
CREATE INDEX idx_members_membership_type ON members(membership_type);

-- Composite index for common search patterns
CREATE INDEX idx_books_author_category ON books(author_id, category_id);
CREATE INDEX idx_members_active_type ON members(is_active, membership_type);

-- CREATE VIEWS

-- View: Books with author and category information
CREATE VIEW book_details AS
SELECT 
    b.book_id,
    b.title,
    b.isbn,
    CONCAT(a.first_name, ' ', a.last_name) AS author_name,
    c.category_name,
    b.publication_year,
    b.pages,
    b.price,
    b.copies_available,
    b.total_copies,
    b.created_at
FROM books b
JOIN authors a ON b.author_id = a.author_id
JOIN categories c ON b.category_id = c.category_id;

-- View: Active members summary
CREATE VIEW active_members_summary AS
SELECT 
    membership_type,
    COUNT(*) as member_count,
    AVG(EXTRACT(YEAR FROM age(date_of_birth))) as average_age
FROM members 
WHERE is_active = TRUE
GROUP BY membership_type;

-- Materialized view for reporting (updates manually for performance)
CREATE MATERIALIZED VIEW books_by_category_stats AS
SELECT 
    c.category_name,
    COUNT(b.book_id) as total_books,
    SUM(b.total_copies) as total_copies,
    SUM(b.copies_available) as available_copies,
    AVG(b.price) as average_price,
    MIN(b.publication_year) as oldest_book_year,
    MAX(b.publication_year) as newest_book_year
FROM categories c
LEFT JOIN books b ON c.category_id = b.category_id
GROUP BY c.category_id, c.category_name
ORDER BY total_books DESC;

-- CREATE STORED FUNCTIONS

-- Function: Calculate member age
CREATE OR REPLACE FUNCTION calculate_member_age(birth_date DATE)
RETURNS INTEGER AS $$
BEGIN
    IF birth_date IS NULL THEN
        RETURN NULL;
    END IF;
    RETURN EXTRACT(YEAR FROM age(birth_date));
END;
$$ LANGUAGE plpgsql;

-- Function: Check book availability
CREATE OR REPLACE FUNCTION is_book_available(book_id_param INTEGER)
RETURNS BOOLEAN AS $$
DECLARE
    available_count INTEGER;
BEGIN
    SELECT copies_available INTO available_count
    FROM books 
    WHERE book_id = book_id_param;
    
    IF available_count IS NULL THEN
        RETURN FALSE;
    END IF;
    
    RETURN available_count > 0;
END;
$$ LANGUAGE plpgsql;

-- Function: Get books by author (returns table)
CREATE OR REPLACE FUNCTION get_books_by_author(author_id_param INTEGER)
RETURNS TABLE(
    book_id INTEGER,
    title VARCHAR(200),
    isbn VARCHAR(13),
    publication_year INTEGER,
    copies_available INTEGER
) AS $$
BEGIN
    RETURN QUERY
    SELECT b.book_id, b.title, b.isbn, b.publication_year, b.copies_available
    FROM books b
    WHERE b.author_id = author_id_param
    ORDER BY b.publication_year DESC;
END;
$$ LANGUAGE plpgsql;

-- CREATE TRIGGERS

-- Function for trigger: Update book updated_at timestamp
CREATE OR REPLACE FUNCTION update_book_timestamp()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Trigger: Automatically update timestamp when book is modified
CREATE TRIGGER trigger_update_book_timestamp
    BEFORE UPDATE ON books
    FOR EACH ROW
    EXECUTE FUNCTION update_book_timestamp();

-- Function for trigger: Validate copies available
CREATE OR REPLACE FUNCTION validate_copies_available()
RETURNS TRIGGER AS $$
BEGIN
    IF NEW.copies_available > NEW.total_copies THEN
        RAISE EXCEPTION 'Available copies cannot exceed total copies';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Trigger: Validate book copies before insert/update
CREATE TRIGGER trigger_validate_copies
    BEFORE INSERT OR UPDATE ON books
    FOR EACH ROW
    EXECUTE FUNCTION validate_copies_available();