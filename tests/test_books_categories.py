from database_manager import DatabaseManager
from datetime import date


def test_books_and_categories():
    db = DatabaseManager(password="root")  # Update password

    if not db.connect():
        print("❌ Failed to connect to database")
        return

    try:
        print("🧪 Testing Books and Categories...")

        # Test 1: Add categories
        print("\n1. Adding categories...")
        fiction_id = db.add_category("Fiction", "Fictional stories and novels")
        science_id = db.add_category("Science", "Scientific books and research")
        history_id = db.add_category("History", "Historical books and biographies")

        print(f"✅ Added categories with IDs: {fiction_id}, {science_id}, {history_id}")

        # Test 2: Get all categories
        print("\n2. Getting all categories...")
        categories = db.get_all_categories()
        for cat in categories:
            print(f"   - {cat['category_name']}: {cat['book_count']} books")

        # Test 3: Add some authors first (for books)
        print("\n3. Adding authors for books...")
        jk_id = db.add_author("J.K.", "Rowling", date(1965, 7, 31), "British")
        orwell_id = db.add_author("George", "Orwell", date(1903, 6, 25), "British")

        # Test 4: Add books
        print("\n4. Adding books...")
        book1_id = db.add_book(
            title="Harry Potter and the Philosopher's Stone",
            isbn="9780747532699",
            author_id=jk_id,
            category_id=fiction_id,
            publication_year=1997,
            pages=223,
            price=12.99,
            total_copies=5,
        )

        book2_id = db.add_book(
            title="1984",
            isbn="9780451524935",
            author_id=orwell_id,
            category_id=fiction_id,
            publication_year=1949,
            pages=328,
            price=10.50,
            total_copies=3,
        )

        print(f"✅ Added books with IDs: {book1_id}, {book2_id}")

        # Test 5: Get book details
        print("\n5. Getting book details...")
        book = db.get_book(book1_id)
        if book:
            print(f"✅ Found: '{book['title']}' by {book['author_name']}")
            print(
                f"   ISBN: {book['isbn']}, Copies: {book['copies_available']}/{book['total_copies']}"
            )

        # Test 6: Search books
        print("\n6. Searching books...")
        results = db.search_books(title="Harry", available_only=True)
        print(f"✅ Found {len(results)} books with 'Harry' in title")
        for book in results:
            print(f"   - {book['title']} ({book['author_name']})")

        # Test 7: Get books by author
        print("\n7. Books by J.K. Rowling...")
        jk_books = db.get_books_by_author(jk_id)
        for book in jk_books:
            print(f"   - {book['title']} ({book['publication_year']})")

        # Test 8: Update book copies
        print("\n8. Updating book copies...")
        success = db.update_book_copies(book1_id, 10)
        if success:
            updated_book = db.get_book(book1_id)
            print(
                f"✅ Updated copies: {updated_book['copies_available']}/{updated_book['total_copies']}"
            )

        # Test 9: Popular books
        print("\n9. Popular books...")
        popular = db.get_popular_books(5)
        for book in popular:
            print(f"   - {book['title']}: {book['times_borrowed']} times borrowed")

        print("\n🎉 All tests passed!")

    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback

        traceback.print_exc()

    finally:
        db.disconnect()


if __name__ == "__main__":
    test_books_and_categories()
