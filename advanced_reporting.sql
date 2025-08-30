-- Connect to library_management database
\c library_management;

-- View: Comprehensive book statistics
CREATE VIEW book_statistics AS
SELECT 
    b.book_id,
    b.title,
    CONCAT(a.first_name, ' ', a.last_name) as author_name,
    c.category_name,
    b.total_copies,
    b.copies_available,
    COUNT(br.borrow_id) as total_borrows,
    COUNT(CASE WHEN br.is_returned = FALSE THEN 1 END) as current_borrows,
    AVG(CASE WHEN br.return_date IS NOT NULL THEN 
        br.return_date - br.borrow_date ELSE NULL END) as avg_borrow_duration,
    SUM(br.fine_amount) as total_fines_generated,
    MAX(br.borrow_date) as last_borrowed_date,
    CASE 
        WHEN COUNT(br.borrow_id) = 0 THEN 'Never Borrowed'
        WHEN COUNT(br.borrow_id) > 10 THEN 'Very Popular'
        WHEN COUNT(br.borrow_id) > 5 THEN 'Popular'
        ELSE 'Moderate'
    END as popularity_rating
FROM books b
JOIN authors a ON b.author_id = a.author_id
JOIN categories c ON b.category_id = c.category_id
LEFT JOIN borrowing_records br ON b.book_id = br.book_id
GROUP BY b.book_id, b.title, a.first_name, a.last_name, c.category_name, 
         b.total_copies, b.copies_available
ORDER BY total_borrows DESC;

-- View: Member activity summary
CREATE VIEW member_activity_summary AS
SELECT 
    m.member_id,
    CONCAT(m.first_name, ' ', m.last_name) as member_name,
    m.membership_type,
    m.membership_date,
    COUNT(br.borrow_id) as total_books_borrowed,
    COUNT(CASE WHEN br.is_returned = FALSE THEN 1 END) as currently_borrowed,
    SUM(CASE WHEN br.return_date IS NOT NULL THEN 
        br.return_date - br.borrow_date ELSE NULL END) as total_days_borrowed,
    COUNT(CASE WHEN br.return_date > br.due_date THEN 1 END) as overdue_returns,
    SUM(br.fine_amount) as total_fines,
    SUM(CASE WHEN f.is_paid = FALSE THEN f.amount ELSE 0 END) as outstanding_fines,
    MAX(br.borrow_date) as last_activity_date,
    CASE 
        WHEN COUNT(br.borrow_id) = 0 THEN 'Inactive'
        WHEN COUNT(br.borrow_id) > 20 THEN 'Very Active'
        WHEN COUNT(br.borrow_id) > 10 THEN 'Active'
        ELSE 'Moderate'
    END as activity_level
FROM members m
LEFT JOIN borrowing_records br ON m.member_id = br.member_id
LEFT JOIN fines f ON m.member_id = f.member_id
GROUP BY m.member_id, m.first_name, m.last_name, m.membership_type, m.membership_date
ORDER BY total_books_borrowed DESC;

-- Function: Get library statistics for a date range
CREATE OR REPLACE FUNCTION get_library_stats(start_date DATE DEFAULT NULL, end_date DATE DEFAULT NULL)
RETURNS TABLE(
    metric_name TEXT,
    metric_value NUMERIC,
    metric_description TEXT
) AS $$
DECLARE
    start_dt DATE := COALESCE(start_date, CURRENT_DATE - INTERVAL '30 days');
    end_dt DATE := COALESCE(end_date, CURRENT_DATE);
BEGIN
    RETURN QUERY
    SELECT 'total_books'::TEXT, COUNT(*)::NUMERIC, 'Total books in library'::TEXT FROM books
    UNION ALL
    SELECT 'total_members'::TEXT, COUNT(*)::NUMERIC, 'Total active members'::TEXT FROM members WHERE is_active = TRUE
    UNION ALL
    SELECT 'books_borrowed'::TEXT, COUNT(*)::NUMERIC, 'Books borrowed in period'::TEXT 
    FROM borrowing_records WHERE borrow_date BETWEEN start_dt AND end_dt
    UNION ALL
    SELECT 'books_returned'::TEXT, COUNT(*)::NUMERIC, 'Books returned in period'::TEXT
    FROM borrowing_records WHERE return_date BETWEEN start_dt AND end_dt
    UNION ALL
    SELECT 'total_fines'::TEXT, COALESCE(SUM(amount), 0)::NUMERIC, 'Total fines in period'::TEXT
    FROM fines WHERE created_at::DATE BETWEEN start_dt AND end_dt
    UNION ALL
    SELECT 'overdue_books'::TEXT, COUNT(*)::NUMERIC, 'Currently overdue books'::TEXT
    FROM borrowing_records WHERE is_returned = FALSE AND due_date < CURRENT_DATE;
END;
$$ LANGUAGE plpgsql;

-- Function: Get top books by category
CREATE OR REPLACE FUNCTION get_top_books_by_category(category_name_param TEXT, limit_param INTEGER DEFAULT 5)
RETURNS TABLE(
    book_title TEXT,
    author_name TEXT,
    borrow_count BIGINT,
    average_rating NUMERIC
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        b.title,
        CONCAT(a.first_name, ' ', a.last_name)::TEXT,
        COUNT(br.borrow_id),
        AVG(5.0 - LEAST(COALESCE(br.fine_amount, 0) / 2.0, 2.0))::NUMERIC -- Simulated rating based on fines
    FROM books b
    JOIN authors a ON b.author_id = a.author_id
    JOIN categories c ON b.category_id = c.category_id
    LEFT JOIN borrowing_records br ON b.book_id = br.book_id
    WHERE c.category_name ILIKE category_name_param
    GROUP BY b.book_id, b.title, a.first_name, a.last_name
    ORDER BY COUNT(br.borrow_id) DESC, AVG(5.0 - LEAST(COALESCE(br.fine_amount, 0) / 2.0, 2.0)) DESC
    LIMIT limit_param;
END;
$$ LANGUAGE plpgsql;