import psycopg2
from psycopg2 import sql, Error
from contextlib import contextmanager
from datetime import datetime, date
import re
import logging
import hashlib
from datetime import datetime, date, timedelta
from decimal import Decimal
import json
import csv
from io import StringIO

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DatabaseManager:
    def __init__(
        self,
        host="localhost",
        database="library_management",
        user="postgres",
        password="root",
        port="5432",
    ):
        self.connection_params = {
            "host": host,
            "database": database,
            "user": user,
            "password": password,
            "port": port,
        }
        self.connection = None

    def connect(self):
        """Establish database connection"""
        try:
            self.connection = psycopg2.connect(**self.connection_params)
            logger.info("✅ Database connection established")
            return True
        except Error as e:
            logger.error(f"❌ Database connection failed: {e}")
            return False

    def disconnect(self):
        """Close database connection"""
        if self.connection:
            self.connection.close()
            logger.info("❌ Database connection closed")

    @contextmanager
    def get_cursor(self):
        """Context manager for database cursor"""
        cursor = self.connection.cursor()
        try:
            yield cursor
        except Exception as e:
            self.connection.rollback()
            logger.error(f"Database operation failed: {e}")
            raise
        else:
            self.connection.commit()
        finally:
            cursor.close()

    def execute_query(self, query, params=None, fetch_one=False, fetch_all=True):
        """Execute SQL query with proper error handling"""
        try:
            with self.get_cursor() as cursor:
                cursor.execute(query, params)

                if fetch_one:
                    return cursor.fetchone()
                elif fetch_all:
                    return cursor.fetchall()
                else:
                    return cursor.rowcount
        except Error as e:
            logger.error(f"Query execution failed: {e}")
            return None

    @staticmethod
    def validate_email(email):
        """Validate email format using regex"""
        pattern = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
        return re.match(pattern, email) is not None

    @staticmethod
    def validate_phone(phone):
        """Validate phone number format"""
        if not phone:
            return True  # Phone is optional
        pattern = r"^\+?[\d\s\-\(\)]{10,15}$"
        return re.match(pattern, phone) is not None

    @staticmethod
    def validate_isbn(isbn):
        """Validate ISBN-13 format"""
        if not isbn:
            return False
        # Remove hyphens and spaces
        isbn_clean = re.sub(r"[\s\-]", "", isbn)
        return len(isbn_clean) == 13 and isbn_clean.isdigit()

    @staticmethod
    def format_date(date_obj):
        """Format date object to string"""
        if isinstance(date_obj, (datetime, date)):
            return date_obj.strftime("%Y-%m-%d")
        return date_obj

    def check_table_exists(self, table_name):
        """Check if table exists in database"""
        query = """
        SELECT EXISTS (
            SELECT FROM information_schema.tables 
            WHERE table_schema = 'public' 
            AND table_name = %s
        );
        """
        result = self.execute_query(query, (table_name,), fetch_one=True)
        return result[0] if result else False

    def add_author(
        self, first_name, last_name, birth_date=None, nationality=None, email=None
    ):
        """Add a new author to the database"""
        # Validation
        if not first_name or not last_name:
            raise ValueError("First name and last name are required")

        if email and not self.validate_email(email):
            raise ValueError("Invalid email format")

        query = """
        INSERT INTO authors (first_name, last_name, birth_date, nationality, email)
        VALUES (%s, %s, %s, %s, %s)
        RETURNING author_id;
        """

        params = (
            first_name.strip(),
            last_name.strip(),
            self.format_date(birth_date) if birth_date else None,
            nationality.strip() if nationality else None,
            email.lower().strip() if email else None,
        )

        result = self.execute_query(query, params, fetch_one=True)
        if result:
            author_id = result[0]
            logger.info(f"✅ Author added successfully with ID: {author_id}")
            return author_id
        return None

    def get_author(self, author_id):
        """Get author by ID"""
        query = """
        SELECT author_id, first_name, last_name, birth_date, 
               nationality, email, created_at, is_active
        FROM authors 
        WHERE author_id = %s;
        """

        result = self.execute_query(query, (author_id,), fetch_one=True)
        if result:
            return {
                "author_id": result[0],
                "first_name": result[1],
                "last_name": result[2],
                "birth_date": result[3],
                "nationality": result[4],
                "email": result[5],
                "created_at": result[6],
                "is_active": result[7],
            }
        return None

    def get_all_authors(self, active_only=True):
        """Get all authors"""
        query = """
        SELECT author_id, first_name, last_name, nationality, email, is_active
        FROM authors 
        """

        if active_only:
            query += " WHERE is_active = TRUE"

        query += " ORDER BY last_name, first_name;"

        results = self.execute_query(query)
        authors = []

        if results:
            for row in results:
                authors.append(
                    {
                        "author_id": row[0],
                        "first_name": row[1],
                        "last_name": row[2],
                        "full_name": f"{row[1]} {row[2]}",
                        "nationality": row[3],
                        "email": row[4],
                        "is_active": row[5],
                    }
                )

        return authors

    def update_author(self, author_id, **kwargs):
        """Update author information"""
        if not kwargs:
            raise ValueError("No fields to update")

        # Build dynamic UPDATE query
        set_clauses = []
        params = []

        for field, value in kwargs.items():
            if field in ["first_name", "last_name", "nationality"]:
                set_clauses.append(f"{field} = %s")
                params.append(value.strip() if value else None)
            elif field == "email":
                if value and not self.validate_email(value):
                    raise ValueError("Invalid email format")
                set_clauses.append("email = %s")
                params.append(value.lower().strip() if value else None)
            elif field == "birth_date":
                set_clauses.append("birth_date = %s")
                params.append(self.format_date(value) if value else None)
            elif field == "is_active":
                set_clauses.append("is_active = %s")
                params.append(bool(value))

        if not set_clauses:
            raise ValueError("No valid fields to update")

        query = f"""
        UPDATE authors 
        SET {', '.join(set_clauses)}
        WHERE author_id = %s
        RETURNING author_id;
        """

        params.append(author_id)
        result = self.execute_query(query, params, fetch_one=True)

        if result:
            logger.info(f"✅ Author {author_id} updated successfully")
            return True
        return False

    def delete_author(self, author_id, soft_delete=True):
        """Delete author (soft delete by default)"""
        if soft_delete:
            return self.update_author(author_id, is_active=False)
        else:
            # Check if author has books first
            check_query = "SELECT COUNT(*) FROM books WHERE author_id = %s;"
            result = self.execute_query(check_query, (author_id,), fetch_one=True)

            if result[0] > 0:
                raise ValueError("Cannot delete author with existing books")

            query = "DELETE FROM authors WHERE author_id = %s RETURNING author_id;"
            result = self.execute_query(query, (author_id,), fetch_one=True)

            if result:
                logger.info(f"✅ Author {author_id} deleted permanently")
                return True
            return False

    def add_category(self, category_name, description=None):
        """Add a new category"""
        if not category_name or not category_name.strip():
            raise ValueError("Category name is required")

        query = """
        INSERT INTO categories (category_name, description)
        VALUES (%s, %s)
        RETURNING category_id;
        """

        params = (category_name.strip(), description.strip() if description else None)
        result = self.execute_query(query, params, fetch_one=True)

        if result:
            category_id = result[0]
            logger.info(f"✅ Category '{category_name}' added with ID: {category_id}")
            return category_id
        return None

    def get_all_categories(self):
        """Get all categories with book counts"""
        query = """
        SELECT c.category_id, c.category_name, c.description, c.created_at,
               COUNT(b.book_id) as book_count
        FROM categories c
        LEFT JOIN books b ON c.category_id = b.category_id
        GROUP BY c.category_id, c.category_name, c.description, c.created_at
        ORDER BY c.category_name;
        """

        results = self.execute_query(query)
        categories = []

        if results:
            for row in results:
                categories.append(
                    {
                        "category_id": row[0],
                        "category_name": row[1],
                        "description": row[2],
                        "created_at": row[3],
                        "book_count": row[4],
                    }
                )

        return categories

    def get_category(self, category_id):
        """Get category by ID"""
        query = "SELECT * FROM categories WHERE category_id = %s;"
        result = self.execute_query(query, (category_id,), fetch_one=True)

        if result:
            return {
                "category_id": result[0],
                "category_name": result[1],
                "description": result[2],
                "created_at": result[3],
            }
        return None

    def add_book(
        self,
        title,
        isbn,
        author_id,
        category_id,
        publication_year,
        pages=None,
        price=None,
        total_copies=1,
    ):
        """Add a new book"""
        # Validation
        if not title or not title.strip():
            raise ValueError("Book title is required")

        if not self.validate_isbn(isbn):
            raise ValueError("Invalid ISBN format")

        # Check if author and category exist
        if not self.get_author(author_id):
            raise ValueError(f"Author with ID {author_id} does not exist")

        if not self.get_category(category_id):
            raise ValueError(f"Category with ID {category_id} does not exist")

        # Check current year
        current_year = datetime.now().year
        if publication_year > current_year:
            raise ValueError("Publication year cannot be in the future")

        query = """
        INSERT INTO books (title, isbn, author_id, category_id, 
                          publication_year, pages, price, total_copies, copies_available)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING book_id;
        """

        params = (
            title.strip(),
            isbn.strip(),
            author_id,
            category_id,
            publication_year,
            pages if pages and pages > 0 else None,
            price if price and price >= 0 else None,
            total_copies,
            total_copies,  # Initially all copies are available
        )

        result = self.execute_query(query, params, fetch_one=True)

        if result:
            book_id = result[0]
            logger.info(f"✅ Book '{title}' added with ID: {book_id}")
            return book_id
        return None

    def get_book(self, book_id):
        """Get book by ID with author and category details"""
        query = """
        SELECT b.book_id, b.title, b.isbn, 
               CONCAT(a.first_name, ' ', a.last_name) as author_name,
               c.category_name, b.publication_year, b.pages, b.price,
               b.total_copies, b.copies_available, b.created_at, b.updated_at,
               a.author_id, c.category_id
        FROM books b
        JOIN authors a ON b.author_id = a.author_id
        JOIN categories c ON b.category_id = c.category_id
        WHERE b.book_id = %s;
        """

        result = self.execute_query(query, (book_id,), fetch_one=True)

        if result:
            return {
                "book_id": result[0],
                "title": result[1],
                "isbn": result[2],
                "author_name": result[3],
                "category_name": result[4],
                "publication_year": result[5],
                "pages": result[6],
                "price": float(result[7]) if result[7] else None,
                "total_copies": result[8],
                "copies_available": result[9],
                "created_at": result[10],
                "updated_at": result[11],
                "author_id": result[12],
                "category_id": result[13],
            }
        return None

    def search_books(
        self,
        title=None,
        author_name=None,
        category_name=None,
        isbn=None,
        available_only=False,
    ):
        """Search books with multiple criteria"""
        base_query = """
        SELECT b.book_id, b.title, b.isbn,
               CONCAT(a.first_name, ' ', a.last_name) as author_name,
               c.category_name, b.publication_year, b.copies_available
        FROM books b
        JOIN authors a ON b.author_id = a.author_id
        JOIN categories c ON b.category_id = c.category_id
        WHERE 1=1
        """

        conditions = []
        params = []

        if title:
            conditions.append("b.title ILIKE %s")
            params.append(f"%{title}%")

        if author_name:
            conditions.append("CONCAT(a.first_name, ' ', a.last_name) ILIKE %s")
            params.append(f"%{author_name}%")

        if category_name:
            conditions.append("c.category_name ILIKE %s")
            params.append(f"%{category_name}%")

        if isbn:
            conditions.append("b.isbn = %s")
            params.append(isbn)

        if available_only:
            conditions.append("b.copies_available > 0")

        # Add conditions to query
        if conditions:
            base_query += " AND " + " AND ".join(conditions)

        base_query += " ORDER BY b.title;"

        results = self.execute_query(base_query, params)
        books = []

        if results:
            for row in results:
                books.append(
                    {
                        "book_id": row[0],
                        "title": row[1],
                        "isbn": row[2],
                        "author_name": row[3],
                        "category_name": row[4],
                        "publication_year": row[5],
                        "copies_available": row[6],
                        "is_available": row[6] > 0,
                    }
                )

        return books

    def get_books_by_author(self, author_id):
        """Get all books by a specific author"""
        query = """
        SELECT b.book_id, b.title, b.isbn, b.publication_year, 
               b.copies_available, c.category_name
        FROM books b
        JOIN categories c ON b.category_id = c.category_id
        WHERE b.author_id = %s
        ORDER BY b.publication_year DESC;
        """

        results = self.execute_query(query, (author_id,))
        books = []

        if results:
            books = [
                {
                    "book_id": row[0],
                    "title": row[1],
                    "isbn": row[2],
                    "publication_year": row[3],
                    "copies_available": row[4],
                    "category_name": row[5],
                }
                for row in results
            ]

        return books

    def update_book_copies(self, book_id, new_total_copies):
        """Update total copies of a book"""
        if new_total_copies < 1:
            raise ValueError("Total copies must be at least 1")

        # Get current book info
        book = self.get_book(book_id)
        if not book:
            raise ValueError("Book not found")

        borrowed_copies = book["total_copies"] - book["copies_available"]

        if new_total_copies < borrowed_copies:
            raise ValueError(
                f"Cannot set total copies below borrowed copies ({borrowed_copies})"
            )

        new_available_copies = new_total_copies - borrowed_copies

        query = """
        UPDATE books 
        SET total_copies = %s, copies_available = %s
        WHERE book_id = %s
        RETURNING book_id;
        """

        result = self.execute_query(
            query, (new_total_copies, new_available_copies, book_id), fetch_one=True
        )

        if result:
            logger.info(f"✅ Book copies updated: {book_id}")
            return True
        return False

    def get_popular_books(self, limit=10):
        """Get most popular books (this will be enhanced when we add borrowing records)"""
        query = """
        SELECT b.book_id, b.title, 
               CONCAT(a.first_name, ' ', a.last_name) as author_name,
               c.category_name, 
               (b.total_copies - b.copies_available) as times_borrowed
        FROM books b
        JOIN authors a ON b.author_id = a.author_id
        JOIN categories c ON b.category_id = c.category_id
        ORDER BY times_borrowed DESC, b.title
        LIMIT %s;
        """

        results = self.execute_query(query, (limit,))
        books = []

        if results:
            for row in results:
                books.append(
                    {
                        "book_id": row[0],
                        "title": row[1],
                        "author_name": row[2],
                        "category_name": row[3],
                        "times_borrowed": row[4],
                    }
                )

        return books

    def add_member(
        self,
        first_name,
        last_name,
        email,
        phone=None,
        address=None,
        date_of_birth=None,
        membership_type="regular",
    ):
        """Add a new member"""
        # Validation
        if not first_name or not last_name:
            raise ValueError("First name and last name are required")

        if not self.validate_email(email):
            raise ValueError("Invalid email format")

        if phone and not self.validate_phone(phone):
            raise ValueError("Invalid phone format")

        if membership_type not in ["regular", "premium", "student"]:
            raise ValueError("Invalid membership type")

        # Check if email already exists
        existing = self.execute_query(
            "SELECT member_id FROM members WHERE email = %s;",
            (email.lower(),),
            fetch_one=True,
        )
        if existing:
            raise ValueError("Email already exists")

        # Age validation for student membership
        if membership_type == "student" and date_of_birth:
            age = self.calculate_age(date_of_birth)
            if age > 25:
                raise ValueError("Student membership requires age 25 or under")

        query = """
        INSERT INTO members (first_name, last_name, email, phone, address, 
                           date_of_birth, membership_type)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        RETURNING member_id;
        """

        params = (
            first_name.strip(),
            last_name.strip(),
            email.lower().strip(),
            phone.strip() if phone else None,
            address.strip() if address else None,
            self.format_date(date_of_birth) if date_of_birth else None,
            membership_type,
        )

        result = self.execute_query(query, params, fetch_one=True)

        if result:
            member_id = result[0]
            logger.info(
                f"✅ Member '{first_name} {last_name}' added with ID: {member_id}"
            )
            return member_id
        return None

    @staticmethod
    def calculate_age(birth_date):
        """Calculate age from birth date"""
        if isinstance(birth_date, str):
            birth_date = datetime.strptime(birth_date, "%Y-%m-%d").date()

        today = date.today()
        age = today.year - birth_date.year

        # Adjust if birthday hasn't occurred this year
        if today < date(today.year, birth_date.month, birth_date.day):
            age -= 1

        return age

    def get_member(self, member_id):
        """Get member by ID with calculated fields"""
        query = """
        SELECT member_id, first_name, last_name, email, phone, address,
               date_of_birth, membership_date, membership_type, is_active, created_at
        FROM members 
        WHERE member_id = %s;
        """

        result = self.execute_query(query, (member_id,), fetch_one=True)

        if result:
            member_data = {
                "member_id": result[0],
                "first_name": result[1],
                "last_name": result[2],
                "full_name": f"{result[1]} {result[2]}",
                "email": result[3],
                "phone": result[4],
                "address": result[5],
                "date_of_birth": result[6],
                "membership_date": result[7],
                "membership_type": result[8],
                "is_active": result[9],
                "created_at": result[10],
            }

            # Calculate additional fields
            if result[6]:  # date_of_birth
                member_data["age"] = self.calculate_age(result[6])
            else:
                member_data["age"] = None

            # Calculate membership duration
            if result[7]:  # membership_date
                membership_days = (date.today() - result[7]).days
                member_data["membership_duration_days"] = membership_days
                member_data["membership_duration_years"] = round(
                    membership_days / 365.25, 1
                )

            return member_data
        return None

    def get_all_members(self, membership_type=None, active_only=True):
        """Get all members with filtering options"""
        query = """
        SELECT member_id, first_name, last_name, email, phone, 
               membership_type, membership_date, is_active, date_of_birth
        FROM members 
        WHERE 1=1
        """

        params = []

        if active_only:
            query += " AND is_active = TRUE"

        if membership_type:
            query += " AND membership_type = %s"
            params.append(membership_type)

        query += " ORDER BY last_name, first_name;"

        results = self.execute_query(query, params)
        members = []

        if results:
            for row in results:
                member = {
                    "member_id": row[0],
                    "first_name": row[1],
                    "last_name": row[2],
                    "full_name": f"{row[1]} {row[2]}",
                    "email": row[3],
                    "phone": row[4],
                    "membership_type": row[5],
                    "membership_date": row[6],
                    "is_active": row[7],
                }

                # Add age if date_of_birth exists
                if row[8]:
                    member["age"] = self.calculate_age(row[8])

                members.append(member)

        return members

    def search_members(self, name=None, email=None, phone=None, membership_type=None):
        """Search members with multiple criteria"""
        query = """
        SELECT member_id, first_name, last_name, email, phone, membership_type, is_active
        FROM members 
        WHERE is_active = TRUE
        """

        conditions = []
        params = []

        if name:
            conditions.append("CONCAT(first_name, ' ', last_name) ILIKE %s")
            params.append(f"%{name}%")

        if email:
            conditions.append("email ILIKE %s")
            params.append(f"%{email}%")

        if phone:
            conditions.append("phone ILIKE %s")
            params.append(f"%{phone}%")

        if membership_type:
            conditions.append("membership_type = %s")
            params.append(membership_type)

        if conditions:
            query += " AND " + " AND ".join(conditions)

        query += " ORDER BY last_name, first_name;"

        results = self.execute_query(query, params)
        members = []

        if results:
            for row in results:
                members.append(
                    {
                        "member_id": row[0],
                        "full_name": f"{row[1]} {row[2]}",
                        "email": row[3],
                        "phone": row[4],
                        "membership_type": row[5],
                        "is_active": row[6],
                    }
                )

        return members

    def update_member(self, member_id, **kwargs):
        """Update member information"""
        if not kwargs:
            raise ValueError("No fields to update")

        # Build dynamic UPDATE query
        set_clauses = []
        params = []

        for field, value in kwargs.items():
            if field in ["first_name", "last_name", "address"]:
                set_clauses.append(f"{field} = %s")
                params.append(value.strip() if value else None)
            elif field == "email":
                if value and not self.validate_email(value):
                    raise ValueError("Invalid email format")
                # Check if email already exists for other members
                existing = self.execute_query(
                    "SELECT member_id FROM members WHERE email = %s AND member_id != %s;",
                    (value.lower(), member_id),
                    fetch_one=True,
                )
                if existing:
                    raise ValueError("Email already exists")
                set_clauses.append("email = %s")
                params.append(value.lower().strip())
            elif field == "phone":
                if value and not self.validate_phone(value):
                    raise ValueError("Invalid phone format")
                set_clauses.append("phone = %s")
                params.append(value.strip() if value else None)
            elif field == "membership_type":
                if value not in ["regular", "premium", "student"]:
                    raise ValueError("Invalid membership type")
                set_clauses.append("membership_type = %s")
                params.append(value)
            elif field == "date_of_birth":
                set_clauses.append("date_of_birth = %s")
                params.append(self.format_date(value) if value else None)
            elif field == "is_active":
                set_clauses.append("is_active = %s")
                params.append(bool(value))

        if not set_clauses:
            raise ValueError("No valid fields to update")

        query = f"""
        UPDATE members 
        SET {', '.join(set_clauses)}
        WHERE member_id = %s
        RETURNING member_id;
        """

        params.append(member_id)
        result = self.execute_query(query, params, fetch_one=True)

        if result:
            logger.info(f"✅ Member {member_id} updated successfully")
            return True
        return False

    def get_membership_statistics(self):
        """Get membership statistics and analytics"""
        stats_query = """
        SELECT 
            membership_type,
            COUNT(*) as total_members,
            COUNT(CASE WHEN is_active = TRUE THEN 1 END) as active_members,
            AVG(CASE 
                WHEN date_of_birth IS NOT NULL 
                THEN EXTRACT(YEAR FROM age(date_of_birth)) 
                ELSE NULL 
            END) as avg_age,
            MIN(membership_date) as oldest_membership,
            MAX(membership_date) as newest_membership
        FROM members 
        GROUP BY membership_type
        ORDER BY total_members DESC;
        """

        results = self.execute_query(stats_query)
        stats = []

        if results:
            for row in results:
                stats.append(
                    {
                        "membership_type": row[0],
                        "total_members": row[1],
                        "active_members": row[2],
                        "inactive_members": row[1] - row[2],
                        "avg_age": round(float(row[3]), 1) if row[3] else None,
                        "oldest_membership": row[4],
                        "newest_membership": row[5],
                    }
                )

        return stats

    def get_members_by_age_group(self):
        """Get members grouped by age ranges"""
        query = """
        SELECT 
            CASE 
                WHEN EXTRACT(YEAR FROM age(date_of_birth)) < 18 THEN 'Under 18'
                WHEN EXTRACT(YEAR FROM age(date_of_birth)) BETWEEN 18 AND 25 THEN '18-25'
                WHEN EXTRACT(YEAR FROM age(date_of_birth)) BETWEEN 26 AND 35 THEN '26-35'
                WHEN EXTRACT(YEAR FROM age(date_of_birth)) BETWEEN 36 AND 50 THEN '36-50'
                WHEN EXTRACT(YEAR FROM age(date_of_birth)) > 50 THEN 'Over 50'
                ELSE 'Unknown'
            END as age_group,
            COUNT(*) as member_count
        FROM members 
        WHERE is_active = TRUE
        GROUP BY age_group
        ORDER BY 
            CASE age_group
                WHEN 'Under 18' THEN 1
                WHEN '18-25' THEN 2
                WHEN '26-35' THEN 3
                WHEN '36-50' THEN 4
                WHEN 'Over 50' THEN 5
                ELSE 6
            END;
        """

        results = self.execute_query(query)
        age_groups = []

        if results:
            for row in results:
                age_groups.append({"age_group": row[0], "member_count": row[1]})

        return age_groups

    def get_borrowing_limits(self, membership_type):
        """Get borrowing limits for a membership type"""
        query = """
        SELECT max_books, borrow_duration_days, fine_per_day, max_fine_amount
        FROM borrowing_limits 
        WHERE membership_type = %s;
        """

        result = self.execute_query(query, (membership_type,), fetch_one=True)

        if result:
            return {
                "max_books": result[0],
                "borrow_duration_days": result[1],
                "fine_per_day": float(result[2]),
                "max_fine_amount": float(result[3]),
            }
        return None

    def can_member_borrow(self, member_id):
        """Check if member can borrow more books"""
        # Get member info
        member = self.get_member(member_id)
        if not member or not member["is_active"]:
            return False, "Member not found or inactive"

        # Get borrowing limits
        limits = self.get_borrowing_limits(member["membership_type"])
        if not limits:
            return False, "Borrowing limits not found"

        # Check current borrowed books
        current_borrowed = self.execute_query(
            """
            SELECT COUNT(*) FROM borrowing_records 
            WHERE member_id = %s AND is_returned = FALSE;
        """,
            (member_id,),
            fetch_one=True,
        )

        current_count = current_borrowed[0] if current_borrowed else 0

        if current_count >= limits["max_books"]:
            return False, f"Maximum books limit reached ({limits['max_books']})"

        # Check outstanding fines
        outstanding_fines = self.execute_query(
            """
            SELECT SUM(amount) FROM fines 
            WHERE member_id = %s AND is_paid = FALSE;
        """,
            (member_id,),
            fetch_one=True,
        )

        fine_amount = float(outstanding_fines[0]) if outstanding_fines[0] else 0.0

        if fine_amount > 0:
            return False, f"Outstanding fines: ${fine_amount:.2f}"

        return True, "Can borrow"

    def borrow_book(self, member_id, book_id, notes=None):
        """Borrow a book with full transaction support"""
        try:
            with self.get_cursor() as cursor:
                # Check if member can borrow
                can_borrow, message = self.can_member_borrow(member_id)
                if not can_borrow:
                    raise ValueError(f"Cannot borrow book: {message}")

                # Check book availability
                cursor.execute(
                    """
                    SELECT copies_available, title FROM books WHERE book_id = %s;
                """,
                    (book_id,),
                )

                book_result = cursor.fetchone()
                if not book_result:
                    raise ValueError("Book not found")

                if book_result[0] <= 0:
                    raise ValueError(f"Book '{book_result[1]}' is not available")

                # Get member's borrowing duration
                cursor.execute(
                    """
                    SELECT membership_type FROM members WHERE member_id = %s;
                """,
                    (member_id,),
                )

                member_result = cursor.fetchone()
                if not member_result:
                    raise ValueError("Member not found")

                limits = self.get_borrowing_limits(member_result[0])

                # Calculate due date
                borrow_date = date.today()
                due_date = borrow_date + timedelta(days=limits["borrow_duration_days"])

                # Insert borrowing record
                cursor.execute(
                    """
                    INSERT INTO borrowing_records 
                    (member_id, book_id, borrow_date, due_date, notes)
                    VALUES (%s, %s, %s, %s, %s)
                    RETURNING borrow_id;
                """,
                    (member_id, book_id, borrow_date, due_date, notes),
                )

                borrow_result = cursor.fetchone()
                borrow_id = borrow_result[0]

                logger.info(
                    f"✅ Book {book_id} borrowed by member {member_id} (Borrow ID: {borrow_id})"
                )

                return {
                    "borrow_id": borrow_id,
                    "due_date": due_date,
                    "borrow_date": borrow_date,
                }

        except Exception as e:
            logger.error(f"Borrowing failed: {e}")
            raise

    def return_book(
        self, borrow_id, return_condition="good", damage_fine=0.0, notes=None
    ):
        """Return a book and calculate fines"""
        try:
            with self.get_cursor() as cursor:
                # Get borrowing record
                cursor.execute(
                    """
                    SELECT br.member_id, br.book_id, br.due_date, br.is_returned,
                           b.title, m.first_name, m.last_name, m.membership_type
                    FROM borrowing_records br
                    JOIN books b ON br.book_id = b.book_id
                    JOIN members m ON br.member_id = m.member_id
                    WHERE br.borrow_id = %s;
                """,
                    (borrow_id,),
                )

                record = cursor.fetchone()
                if not record:
                    raise ValueError("Borrowing record not found")

                if record[3]:  # is_returned
                    raise ValueError("Book already returned")

                return_date = date.today()
                member_id, book_id, due_date = record[0], record[1], record[2]
                membership_type = record[7]

                # Calculate overdue fine
                overdue_fine = 0.0
                if return_date > due_date:
                    overdue_days = (return_date - due_date).days
                    limits = self.get_borrowing_limits(membership_type)
                    daily_fine = limits["fine_per_day"]
                    overdue_fine = min(
                        overdue_days * daily_fine, limits["max_fine_amount"]
                    )

                # Update borrowing record
                total_fine = overdue_fine + damage_fine
                cursor.execute(
                    """
                    UPDATE borrowing_records 
                    SET return_date = %s, is_returned = TRUE, 
                        fine_amount = %s, notes = COALESCE(notes || ' | ', '') || %s
                    WHERE borrow_id = %s;
                """,
                    (
                        return_date,
                        total_fine,
                        notes or f"Returned in {return_condition} condition",
                        borrow_id,
                    ),
                )

                # Add fines if any
                if overdue_fine > 0:
                    cursor.execute(
                        """
                        INSERT INTO fines (member_id, borrow_id, fine_type, amount, description)
                        VALUES (%s, %s, 'overdue', %s, %s);
                    """,
                        (
                            member_id,
                            borrow_id,
                            overdue_fine,
                            f"Overdue by {(return_date - due_date).days} days",
                        ),
                    )

                if damage_fine > 0:
                    cursor.execute(
                        """
                        INSERT INTO fines (member_id, borrow_id, fine_type, amount, description)
                        VALUES (%s, %s, 'damage', %s, %s);
                    """,
                        (
                            member_id,
                            borrow_id,
                            damage_fine,
                            f"Damage fine: {return_condition}",
                        ),
                    )

                logger.info(
                    f"✅ Book returned - Borrow ID: {borrow_id}, Total fine: ${total_fine:.2f}"
                )

                return {
                    "return_date": return_date,
                    "overdue_days": max(0, (return_date - due_date).days),
                    "overdue_fine": overdue_fine,
                    "damage_fine": damage_fine,
                    "total_fine": total_fine,
                    "book_title": record[4],
                }

        except Exception as e:
            logger.error(f"Return failed: {e}")
            raise

    def get_member_borrowing_history(self, member_id, include_current=True):
        """Get member's complete borrowing history"""
        query = """
        SELECT br.borrow_id, b.title, br.borrow_date, br.due_date, 
               br.return_date, br.fine_amount, br.is_returned,
               CONCAT(a.first_name, ' ', a.last_name) as author_name
        FROM borrowing_records br
        JOIN books b ON br.book_id = b.book_id
        JOIN authors a ON b.author_id = a.author_id
        WHERE br.member_id = %s
        """

        if not include_current:
            query += " AND br.is_returned = TRUE"

        query += " ORDER BY br.borrow_date DESC;"

        results = self.execute_query(query, (member_id,))
        history = []

        if results:
            for row in results:
                record = {
                    "borrow_id": row[0],
                    "book_title": row[1],
                    "author_name": row[7],
                    "borrow_date": row[2],
                    "due_date": row[3],
                    "return_date": row[4],
                    "fine_amount": float(row[5]) if row[5] else 0.0,
                    "is_returned": row[6],
                    "status": (
                        "Returned"
                        if row[6]
                        else ("Overdue" if row[3] < date.today() else "Current")
                    ),
                }

                if not row[6]:  # Not returned
                    days_remaining = (row[3] - date.today()).days
                    record["days_remaining"] = days_remaining

                history.append(record)

        return history

    def get_overdue_books(self):
        """Get all overdue books"""
        query = """
        SELECT br.borrow_id, CONCAT(m.first_name, ' ', m.last_name) as member_name,
               m.email, b.title, br.borrow_date, br.due_date,
               CURRENT_DATE - br.due_date as days_overdue,
               bl.fine_per_day
        FROM borrowing_records br
        JOIN members m ON br.member_id = m.member_id
        JOIN books b ON br.book_id = b.book_id
        JOIN borrowing_limits bl ON m.membership_type = bl.membership_type
        WHERE br.is_returned = FALSE 
        AND br.due_date < CURRENT_DATE
        ORDER BY days_overdue DESC;
        """

        results = self.execute_query(query)
        overdue_books = []

        if results:
            for row in results:
                overdue_books.append(
                    {
                        "borrow_id": row[0],
                        "member_name": row[1],
                        "member_email": row[2],
                        "book_title": row[3],
                        "borrow_date": row[4],
                        "due_date": row[5],
                        "days_overdue": row[6],
                        "estimated_fine": float(row[6]) * float(row[7]),
                    }
                )

        return overdue_books

    def pay_fine(self, member_id, amount_paid):
        """Pay outstanding fines for a member"""
        try:
            with self.get_cursor() as cursor:
                # Get unpaid fines
                cursor.execute(
                    """
                    SELECT fine_id, amount FROM fines 
                    WHERE member_id = %s AND is_paid = FALSE
                    ORDER BY created_at;
                """,
                    (member_id,),
                )

                unpaid_fines = cursor.fetchall()
                if not unpaid_fines:
                    raise ValueError("No unpaid fines found")

                remaining_payment = Decimal(str(amount_paid))
                fines_paid = []

                for fine_id, fine_amount in unpaid_fines:
                    if remaining_payment <= 0:
                        break

                    fine_amount_decimal = Decimal(str(fine_amount))

                    if remaining_payment >= fine_amount_decimal:
                        # Pay full fine
                        cursor.execute(
                            """
                            UPDATE fines SET is_paid = TRUE, paid_at = CURRENT_TIMESTAMP
                            WHERE fine_id = %s;
                        """,
                            (fine_id,),
                        )

                        remaining_payment -= fine_amount_decimal
                        fines_paid.append(
                            {"fine_id": fine_id, "amount": float(fine_amount_decimal)}
                        )

                total_paid = float(Decimal(str(amount_paid)) - remaining_payment)

                logger.info(
                    f"✅ Paid ${total_paid:.2f} in fines for member {member_id}"
                )

                return {
                    "total_paid": total_paid,
                    "remaining_balance": float(remaining_payment),
                    "fines_paid_count": len(fines_paid),
                }

        except Exception as e:
            logger.error(f"Fine payment failed: {e}")
            raise

    def get_library_dashboard_stats(self):
        """Get comprehensive library statistics for dashboard"""
        # Use the PostgreSQL function
        basic_stats = self.execute_query("SELECT * FROM get_library_stats();")

        # Additional custom statistics
        additional_queries = {
            "popular_books": """
                SELECT b.title, COUNT(br.borrow_id) as borrow_count
                FROM books b
                LEFT JOIN borrowing_records br ON b.book_id = br.book_id
                GROUP BY b.book_id, b.title
                ORDER BY borrow_count DESC
                LIMIT 5;
            """,
            "active_members": """
                SELECT CONCAT(m.first_name, ' ', m.last_name) as member_name, 
                       COUNT(br.borrow_id) as books_borrowed
                FROM members m
                LEFT JOIN borrowing_records br ON m.member_id = br.member_id
                WHERE m.is_active = TRUE
                GROUP BY m.member_id, m.first_name, m.last_name
                ORDER BY books_borrowed DESC
                LIMIT 5;
            """,
            "category_distribution": """
                SELECT c.category_name, COUNT(b.book_id) as book_count,
                       COUNT(br.borrow_id) as total_borrows
                FROM categories c
                LEFT JOIN books b ON c.category_id = b.category_id
                LEFT JOIN borrowing_records br ON b.book_id = br.book_id
                GROUP BY c.category_id, c.category_name
                ORDER BY book_count DESC;
            """,
            "monthly_activity": """
                SELECT 
                    TO_CHAR(borrow_date, 'YYYY-MM') as month,
                    COUNT(*) as borrows,
                    COUNT(CASE WHEN return_date IS NOT NULL THEN 1 END) as returns
                FROM borrowing_records
                WHERE borrow_date >= CURRENT_DATE - INTERVAL '12 months'
                GROUP BY TO_CHAR(borrow_date, 'YYYY-MM')
                ORDER BY month DESC
                LIMIT 12;
            """,
        }

        dashboard_data = {"basic_stats": {}, "detailed_stats": {}}

        # Process basic stats
        if basic_stats:
            for row in basic_stats:
                dashboard_data["basic_stats"][row[0]] = {
                    "value": float(row[1]),
                    "description": row[2],
                }

        # Process detailed stats
        for stat_name, query in additional_queries.items():
            results = self.execute_query(query)
            if results:
                if stat_name in ["popular_books", "active_members"]:
                    dashboard_data["detailed_stats"][stat_name] = [
                        {"name": row[0], "count": row[1]} for row in results
                    ]
                elif stat_name == "category_distribution":
                    dashboard_data["detailed_stats"][stat_name] = [
                        {
                            "category": row[0],
                            "books": row[1],
                            "borrows": row[2] if row[2] else 0,
                        }
                        for row in results
                    ]
                elif stat_name == "monthly_activity":
                    dashboard_data["detailed_stats"][stat_name] = [
                        {"month": row[0], "borrows": row[1], "returns": row[2]}
                        for row in results
                    ]

        return dashboard_data

    def generate_book_report(self, format_type="dict"):
        """Generate comprehensive book report"""
        query = "SELECT * FROM book_statistics ORDER BY total_borrows DESC;"
        results = self.execute_query(query)

        if format_type.lower() == "csv":
            return self._format_as_csv(
                results,
                [
                    "book_id",
                    "title",
                    "author_name",
                    "category_name",
                    "total_copies",
                    "copies_available",
                    "total_borrows",
                    "current_borrows",
                    "avg_borrow_duration",
                    "total_fines_generated",
                    "last_borrowed_date",
                    "popularity_rating",
                ],
            )

        elif format_type.lower() == "json":
            report_data = []
            if results:
                for row in results:
                    report_data.append(
                        {
                            "book_id": row[0],
                            "title": row[1],
                            "author_name": row[2],
                            "category_name": row[3],
                            "total_copies": row[4],
                            "copies_available": row[5],
                            "total_borrows": row[6],
                            "current_borrows": row[7],
                            "avg_borrow_duration": float(row[8]) if row[8] else None,
                            "total_fines_generated": float(row[9]) if row[9] else 0.0,
                            "last_borrowed_date": (
                                row[10].isoformat() if row[10] else None
                            ),
                            "popularity_rating": row[11],
                        }
                    )
            return json.dumps(report_data, indent=2)

        # Default: return as list of dictionaries
        return (
            [
                {
                    "book_id": row[0],
                    "title": row[1],
                    "author_name": row[2],
                    "category_name": row[3],
                    "total_borrows": row[6],
                    "popularity_rating": row[11],
                }
                for row in results
            ]
            if results
            else []
        )

    def generate_member_activity_report(self, activity_level=None):
        """Generate member activity report"""
        query = "SELECT * FROM member_activity_summary"
        params = []

        if activity_level:
            query += " WHERE activity_level = %s"
            params.append(activity_level)

        query += " ORDER BY total_books_borrowed DESC;"

        results = self.execute_query(query, params)
        members = []

        if results:
            for row in results:
                members.append(
                    {
                        "member_id": row[0],
                        "member_name": row[1],
                        "membership_type": row[2],
                        "membership_date": row[3],
                        "total_books_borrowed": row[4],
                        "currently_borrowed": row[5],
                        "total_days_borrowed": row[6] if row[6] else 0,
                        "overdue_returns": row[7],
                        "total_fines": float(row[8]) if row[8] else 0.0,
                        "outstanding_fines": float(row[9]) if row[9] else 0.0,
                        "last_activity_date": row[10],
                        "activity_level": row[11],
                    }
                )

        return members

    def get_financial_report(self, start_date=None, end_date=None):
        """Generate financial report with fine collections"""
        if not start_date:
            start_date = date.today() - timedelta(days=30)
        if not end_date:
            end_date = date.today()

        queries = {
            "fine_summary": """
                SELECT 
                    fine_type,
                    COUNT(*) as fine_count,
                    SUM(amount) as total_amount,
                    SUM(CASE WHEN is_paid THEN amount ELSE 0 END) as paid_amount,
                    SUM(CASE WHEN NOT is_paid THEN amount ELSE 0 END) as outstanding_amount
                FROM fines
                WHERE created_at::DATE BETWEEN %s AND %s
                GROUP BY fine_type
                ORDER BY total_amount DESC;
            """,
            "daily_collections": """
                SELECT 
                    paid_at::DATE as collection_date,
                    COUNT(*) as transactions,
                    SUM(amount) as total_collected
                FROM fines
                WHERE is_paid = TRUE AND paid_at::DATE BETWEEN %s AND %s
                GROUP BY paid_at::DATE
                ORDER BY collection_date DESC;
            """,
            "member_fine_rankings": """
                SELECT 
                    CONCAT(m.first_name, ' ', m.last_name) as member_name,
                    m.membership_type,
                    COUNT(f.fine_id) as total_fines,
                    SUM(f.amount) as total_fine_amount,
                    SUM(CASE WHEN f.is_paid THEN f.amount ELSE 0 END) as paid_amount
                FROM members m
                JOIN fines f ON m.member_id = f.member_id
                WHERE f.created_at::DATE BETWEEN %s AND %s
                GROUP BY m.member_id, m.first_name, m.last_name, m.membership_type
                ORDER BY total_fine_amount DESC
                LIMIT 10;
            """,
        }

        report = {}
        params = (start_date, end_date)

        for report_name, query in queries.items():
            results = self.execute_query(query, params)

            if report_name == "fine_summary":
                report[report_name] = (
                    [
                        {
                            "fine_type": row[0],
                            "fine_count": row[1],
                            "total_amount": float(row[2]),
                            "paid_amount": float(row[3]),
                            "outstanding_amount": float(row[4]),
                            "collection_rate": (
                                (float(row[3]) / float(row[2]) * 100)
                                if row[2] > 0
                                else 0
                            ),
                        }
                        for row in results
                    ]
                    if results
                    else []
                )

            elif report_name == "daily_collections":
                report[report_name] = (
                    [
                        {
                            "date": row[0].isoformat(),
                            "transactions": row[1],
                            "amount": float(row[2]),
                        }
                        for row in results
                    ]
                    if results
                    else []
                )

            elif report_name == "member_fine_rankings":
                report[report_name] = (
                    [
                        {
                            "member_name": row[0],
                            "membership_type": row[1],
                            "total_fines": row[2],
                            "total_amount": float(row[3]),
                            "paid_amount": float(row[4]),
                        }
                        for row in results
                    ]
                    if results
                    else []
                )

        return report

    def _format_as_csv(self, data, headers):
        """Helper method to format data as CSV string"""
        output = StringIO()
        writer = csv.writer(output)

        # Write headers
        writer.writerow(headers)

        # Write data
        if data:
            writer.writerows(data)

        csv_string = output.getvalue()
        output.close()

        return csv_string

    def get_book_recommendations(self, member_id, limit=5):
        """Get book recommendations for a member based on borrowing history"""
        query = """
        WITH member_categories AS (
            SELECT c.category_id, c.category_name, COUNT(*) as category_interest
            FROM borrowing_records br
            JOIN books b ON br.book_id = b.book_id
            JOIN categories c ON b.category_id = c.category_id
            WHERE br.member_id = %s
            GROUP BY c.category_id, c.category_name
        ),
        member_authors AS (
            SELECT a.author_id, CONCAT(a.first_name, ' ', a.last_name) as author_name, 
                   COUNT(*) as author_interest
            FROM borrowing_records br
            JOIN books b ON br.book_id = b.book_id
            JOIN authors a ON b.author_id = a.author_id
            WHERE br.member_id = %s
            GROUP BY a.author_id, a.first_name, a.last_name
        )
        SELECT DISTINCT
            b.book_id,
            b.title,
            CONCAT(a.first_name, ' ', a.last_name) as author_name,
            c.category_name,
            b.copies_available,
            COALESCE(mc.category_interest, 0) + COALESCE(ma.author_interest, 0) as recommendation_score,
            'Based on your interest in ' || 
            CASE 
                WHEN mc.category_interest > 0 AND ma.author_interest > 0 
                THEN c.category_name || ' and books by ' || CONCAT(a.first_name, ' ', a.last_name)
                WHEN mc.category_interest > 0 THEN c.category_name || ' books'
                WHEN ma.author_interest > 0 THEN 'books by ' || CONCAT(a.first_name, ' ', a.last_name)
                ELSE 'popular books'
            END as recommendation_reason
        FROM books b
        JOIN authors a ON b.author_id = a.author_id
        JOIN categories c ON b.category_id = c.category_id
        LEFT JOIN member_categories mc ON c.category_id = mc.category_id
        LEFT JOIN member_authors ma ON a.author_id = ma.author_id
        WHERE b.copies_available > 0
        AND b.book_id NOT IN (
            SELECT book_id FROM borrowing_records 
            WHERE member_id = %s AND is_returned = FALSE
        )
        AND b.book_id NOT IN (
            SELECT book_id FROM borrowing_records 
            WHERE member_id = %s AND return_date IS NOT NULL
        )
        ORDER BY recommendation_score DESC, b.title
        LIMIT %s;
        """

        results = self.execute_query(
            query, (member_id, member_id, member_id, member_id, limit)
        )
        recommendations = []

        if results:
            for row in results:
                recommendations.append(
                    {
                        "book_id": row[0],
                        "title": row[1],
                        "author_name": row[2],
                        "category_name": row[3],
                        "copies_available": row[4],
                        "recommendation_score": row[5],
                        "reason": row[6],
                    }
                )

        return recommendations
