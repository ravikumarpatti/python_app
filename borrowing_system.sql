-- Connect to library_management database
\c library_management;

-- Create borrowing records table
CREATE TABLE borrowing_records (
    borrow_id SERIAL PRIMARY KEY,
    member_id INTEGER NOT NULL,
    book_id INTEGER NOT NULL,
    borrow_date DATE DEFAULT CURRENT_DATE,
    due_date DATE NOT NULL,
    return_date DATE,
    fine_amount DECIMAL(10,2) DEFAULT 0.00,
    is_returned BOOLEAN DEFAULT FALSE,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (member_id) REFERENCES members(member_id) ON DELETE RESTRICT,
    FOREIGN KEY (book_id) REFERENCES books(book_id) ON DELETE RESTRICT,
    CONSTRAINT check_dates CHECK (due_date >= borrow_date),
    CONSTRAINT check_return_date CHECK (return_date IS NULL OR return_date >= borrow_date)
);

-- Create fines table for detailed fine tracking
CREATE TABLE fines (
    fine_id SERIAL PRIMARY KEY,
    member_id INTEGER NOT NULL,
    borrow_id INTEGER NOT NULL,
    fine_type VARCHAR(50) NOT NULL CHECK (fine_type IN ('overdue', 'damage', 'lost')),
    amount DECIMAL(10,2) NOT NULL CHECK (amount >= 0),
    description TEXT,
    is_paid BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    paid_at TIMESTAMP,
    FOREIGN KEY (member_id) REFERENCES members(member_id) ON DELETE RESTRICT,
    FOREIGN KEY (borrow_id) REFERENCES borrowing_records(borrow_id) ON DELETE CASCADE
);

-- Create borrowing limits table
CREATE TABLE borrowing_limits (
    membership_type VARCHAR(20) PRIMARY KEY,
    max_books INTEGER NOT NULL CHECK (max_books > 0),
    borrow_duration_days INTEGER NOT NULL CHECK (borrow_duration_days > 0),
    fine_per_day DECIMAL(5,2) NOT NULL CHECK (fine_per_day >= 0),
    max_fine_amount DECIMAL(10,2) NOT NULL CHECK (max_fine_amount >= 0)
);

-- Insert borrowing limits for each membership type
INSERT INTO borrowing_limits VALUES 
('regular', 3, 14, 0.50, 10.00),
('premium', 7, 21, 0.25, 15.00),
('student', 5, 14, 0.25, 8.00);

-- Create indexes for borrowing system
CREATE INDEX idx_borrowing_records_member_id ON borrowing_records(member_id);
CREATE INDEX idx_borrowing_records_book_id ON borrowing_records(book_id);
CREATE INDEX idx_borrowing_records_dates ON borrowing_records(borrow_date, due_date, return_date);
CREATE INDEX idx_borrowing_records_returned ON borrowing_records(is_returned);
CREATE INDEX idx_fines_member_id ON fines(member_id);
CREATE INDEX idx_fines_paid ON fines(is_paid);

-- Function to update borrowing record timestamp
CREATE OR REPLACE FUNCTION update_borrowing_timestamp()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Trigger for borrowing records
CREATE TRIGGER trigger_update_borrowing_timestamp
    BEFORE UPDATE ON borrowing_records
    FOR EACH ROW
    EXECUTE FUNCTION update_borrowing_timestamp();

-- Function to automatically update book availability
CREATE OR REPLACE FUNCTION update_book_availability()
RETURNS TRIGGER AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        -- Book borrowed: decrease available copies
        UPDATE books 
        SET copies_available = copies_available - 1 
        WHERE book_id = NEW.book_id;
        RETURN NEW;
    ELSIF TG_OP = 'UPDATE' THEN
        -- Book returned: increase available copies
        IF OLD.is_returned = FALSE AND NEW.is_returned = TRUE THEN
            UPDATE books 
            SET copies_available = copies_available + 1 
            WHERE book_id = NEW.book_id;
        END IF;
        RETURN NEW;
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

-- Trigger to automatically update book availability
CREATE TRIGGER trigger_update_book_availability
    AFTER INSERT OR UPDATE ON borrowing_records
    FOR EACH ROW
    EXECUTE FUNCTION update_book_availability();