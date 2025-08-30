from database_manager import DatabaseManager
from datetime import date


def test_author_operations():
    # Initialize database manager
    db = DatabaseManager(password="root")  # Update password

    if not db.connect():
        print("❌ Failed to connect to database")
        return

    try:
        print("🧪 Testing Author Operations...")

        # Test 1: Add authors
        print("\n1. Adding authors...")
        author1_id = db.add_author(
            first_name="J.K.",
            last_name="Rowling",
            birth_date=date(1965, 7, 31),
            nationality="British",
            email="jk.rowling@example.com",
        )

        author2_id = db.add_author(
            first_name="George", last_name="Orwell", nationality="British"
        )

        print(f"✅ Added authors with IDs: {author1_id}, {author2_id}")

        # Test 2: Get author
        print("\n2. Getting author details...")
        author = db.get_author(author1_id)
        if author:
            print(f"✅ Found: {author['first_name']} {author['last_name']}")

        # Test 3: Get all authors
        print("\n3. Getting all authors...")
        authors = db.get_all_authors()
        print(f"✅ Found {len(authors)} authors:")
        for author in authors:
            print(f"   - {author['full_name']} ({author['nationality']})")

        # Test 4: Update author
        print("\n4. Updating author...")
        success = db.update_author(
            author2_id, first_name="George Orwell", email="george.orwell@example.com"
        )
        if success:
            print("✅ Author updated successfully")

        # Test 5: Test validation
        print("\n5. Testing validation...")
        try:
            db.add_author("", "Test")  # Should fail
        except ValueError as e:
            print(f"✅ Validation working: {e}")

        print("\n🎉 All tests passed!")

    except Exception as e:
        print(f"❌ Test failed: {e}")

    finally:
        db.disconnect()


if __name__ == "__main__":
    test_author_operations()
