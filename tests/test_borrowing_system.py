from database_manager import DatabaseManager
from datetime import date, timedelta


def test_borrowing_system():
    db = DatabaseManager(password="root")  # Update password

    if not db.connect():
        print("❌ Failed to connect to database")
        return

    try:
        print("🧪 Testing Borrowing System...")

        # First run the SQL script to create borrowing tables
        print("\n⚠️  Make sure you've run 'borrowing_system.sql' first!")

        # Test 1: Check borrowing limits
        print("\n1. Checking borrowing limits...")
        limits = db.get_borrowing_limits("premium")
        if limits:
            print(
                f"✅ Premium limits: {limits['max_books']} books, {limits['borrow_duration_days']} days"
            )
            print(
                f"   Fine: ${limits['fine_per_day']}/day, Max: ${limits['max_fine_amount']}"
            )

        # Test 2: Get some existing members and books for testing
        print("\n2. Getting test data...")
        members = db.get_all_members()
        books = db.search_books(available_only=True)

        if not members or not books:
            print("❌ Need members and books for testing. Run previous tests first.")
            return

        test_member_id = members[0]["member_id"]
        test_book_id = books[0]["book_id"]

        print(f"✅ Using member: {members[0]['full_name']} (ID: {test_member_id})")
        print(f"✅ Using book: {books[0]['title']} (ID: {test_book_id})")

        # Test 3: Check if member can borrow
        print("\n3. Checking if member can borrow...")
        can_borrow, message = db.can_member_borrow(test_member_id)
        print(f"✅ Can borrow: {can_borrow} - {message}")

        # Test 4: Borrow a book
        if can_borrow:
            print("\n4. Borrowing a book...")
            borrow_result = db.borrow_book(
                member_id=test_member_id, book_id=test_book_id, notes="Test borrowing"
            )

            if borrow_result:
                borrow_id = borrow_result["borrow_id"]
                print(f"✅ Book borrowed successfully!")
                print(f"   Borrow ID: {borrow_id}")
                print(f"   Due date: {borrow_result['due_date']}")

                # Test 5: Check borrowing history
                print("\n5. Checking borrowing history...")
                history = db.get_member_borrowing_history(test_member_id)
                print(f"✅ Found {len(history)} borrowing records:")
                for record in history[:2]:  # Show first 2
                    status = record["status"]
                    if "days_remaining" in record:
                        status += f" ({record['days_remaining']} days remaining)"
                    print(f"   - {record['book_title']}: {status}")

                # Test 6: Try to borrow the same book again (should fail)
                print("\n6. Testing duplicate borrowing...")
                try:
                    db.borrow_book(test_member_id, test_book_id)
                    print("❌ Should have failed!")
                except ValueError as e:
                    print(f"✅ Correctly prevented duplicate borrowing: {e}")

                # Test 7: Return the book
                print("\n7. Returning the book...")
                return_result = db.return_book(
                    borrow_id=borrow_id, return_condition="good", notes="Test return"
                )

                if return_result:
                    print(f"✅ Book returned successfully!")
                    print(f"   Overdue days: {return_result['overdue_days']}")
                    print(f"   Total fine: ${return_result['total_fine']:.2f}")

                # Test 8: Test overdue scenario (create a backdated borrow)
                print("\n8. Testing overdue calculation...")
                # This would require manually updating a record to simulate overdue

        # Test 9: Check overdue books
        print("\n9. Checking overdue books...")
        overdue = db.get_overdue_books()
        print(f"✅ Found {len(overdue)} overdue books")
        for book in overdue[:2]:  # Show first 2 if any
            print(
                f"   - {book['book_title']} by {book['member_name']}: {book['days_overdue']} days overdue"
            )

        # Test 10: Borrowing limits test
        print("\n10. Testing borrowing limits...")
        # Try borrowing multiple books to test limits
        available_books = db.search_books(available_only=True)
        borrowed_count = 0

        for book in available_books[:2]:  # Try to borrow 2 more books
            try:
                can_borrow, msg = db.can_member_borrow(test_member_id)
                if can_borrow:
                    result = db.borrow_book(test_member_id, book["book_id"])
                    if result:
                        borrowed_count += 1
                        print(f"   ✅ Borrowed: {book['title']}")
                else:
                    print(f"   ❌ Cannot borrow more: {msg}")
                    break
            except Exception as e:
                print(f"   ❌ Borrowing failed: {e}")
                break

        print(f"✅ Successfully borrowed {borrowed_count} additional books")

        print("\n🎉 Borrowing system tests completed!")

    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback

        traceback.print_exc()

    finally:
        db.disconnect()


if __name__ == "__main__":
    test_borrowing_system()
