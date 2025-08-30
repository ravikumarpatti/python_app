import sys
import os
from datetime import datetime, date
from database_manager import DatabaseManager
from config import Config
import logging


class LibraryCLI:
    """Command-line interface for the Library Management System"""

    def __init__(self):
        self.config = Config()
        self.db = None
        self.logger = logging.getLogger(__name__)
        self.current_user = None

        # Connect to database
        self.connect_database()

    def connect_database(self):
        """Connect to the database using configuration"""
        try:
            db_config = self.config.get("database")
            self.db = DatabaseManager(**db_config)

            if self.db.connect():
                self.logger.info("Database connection established")
                return True
            else:
                print("❌ Failed to connect to database")
                return False
        except Exception as e:
            print(f"❌ Database connection error: {e}")
            return False

    def display_header(self):
        """Display application header"""
        library_name = self.config.get("library_settings.library_name")
        version = self.config.get("application.version")

        print("\n" + "=" * 60)
        print(f"📚 {library_name}")
        print(f"Version {version}")
        print("=" * 60)

        if self.current_user:
            print(f"👤 Logged in as: {self.current_user}")

        print()

    def display_main_menu(self):
        """Display the main menu"""
        self.display_header()

        menu_items = [
            "📖 Book Management",
            "👥 Member Management",
            "📋 Borrowing System",
            "📊 Reports & Analytics",
            "⚙️  System Administration",
            "❓ Help & Information",
            "🚪 Exit",
        ]

        print("MAIN MENU:")
        print("-" * 30)

        for i, item in enumerate(menu_items, 1):
            print(f"{i}. {item}")

        print("-" * 30)

    def get_user_choice(self, max_option):
        """Get and validate user menu choice"""
        while True:
            try:
                choice = input(f"\nEnter your choice (1-{max_option}): ").strip()

                if choice.lower() in ["q", "quit", "exit"]:
                    return "exit"

                choice_int = int(choice)
                if 1 <= choice_int <= max_option:
                    return choice_int
                else:
                    print(f"❌ Please enter a number between 1 and {max_option}")

            except ValueError:
                print("❌ Please enter a valid number")
            except KeyboardInterrupt:
                print("\n\n👋 Goodbye!")
                return "exit"

    def book_management_menu(self):
        """Book management submenu"""
        while True:
            print("\n📖 BOOK MANAGEMENT")
            print("-" * 30)

            options = [
                "Add New Book",
                "Search Books",
                "View Book Details",
                "Update Book Information",
                "Manage Book Copies",
                "Add Author",
                "Add Category",
                "Popular Books Report",
                "Back to Main Menu",
            ]

            for i, option in enumerate(options, 1):
                print(f"{i}. {option}")

            choice = self.get_user_choice(len(options))

            if choice == "exit" or choice == len(options):
                break

            try:
                if choice == 1:
                    self.add_new_book()
                elif choice == 2:
                    self.search_books()
                elif choice == 3:
                    self.view_book_details()
                elif choice == 4:
                    self.update_book_info()
                elif choice == 5:
                    self.manage_book_copies()
                elif choice == 6:
                    self.add_author()
                elif choice == 7:
                    self.add_category()
                elif choice == 8:
                    self.popular_books_report()

            except Exception as e:
                print(f"❌ Error: {e}")
                self.logger.error(f"Book management error: {e}")

    def add_new_book(self):
        """Add a new book to the library"""
        print("\n➕ ADD NEW BOOK")
        print("-" * 20)

        try:
            # Get book information
            title = input("Book Title: ").strip()
            if not title:
                print("❌ Title is required")
                return

            isbn = input("ISBN (13 digits): ").strip()
            if not self.db.validate_isbn(isbn):
                print("❌ Invalid ISBN format")
                return

            # Show available authors
            authors = self.db.get_all_authors()
            if not authors:
                print("❌ No authors found. Please add an author first.")
                return

            print("\nAvailable Authors:")
            for i, author in enumerate(authors[:10], 1):  # Show first 10
                print(f"{i}. {author['full_name']} ({author['nationality']})")

            author_choice = int(input("\nSelect author number: ")) - 1
            if 0 <= author_choice < len(authors):
                author_id = authors[author_choice]["author_id"]
            else:
                print("❌ Invalid author selection")
                return

            # Show available categories
            categories = self.db.get_all_categories()
            if not categories:
                print("❌ No categories found. Please add a category first.")
                return

            print("\nAvailable Categories:")
            for i, cat in enumerate(categories, 1):
                print(f"{i}. {cat['category_name']}")

            cat_choice = int(input("\nSelect category number: ")) - 1
            if 0 <= cat_choice < len(categories):
                category_id = categories[cat_choice]["category_id"]
            else:
                print("❌ Invalid category selection")
                return

            # Get additional information
            year = int(input("Publication Year: "))
            pages = input("Number of Pages (optional): ").strip()
            pages = int(pages) if pages else None

            price = input("Price (optional): ").strip()
            price = float(price) if price else None

            copies = int(input("Total Copies: ") or "1")

            # Add the book
            book_id = self.db.add_book(
                title=title,
                isbn=isbn,
                author_id=author_id,
                category_id=category_id,
                publication_year=year,
                pages=pages,
                price=price,
                total_copies=copies,
            )

            if book_id:
                print(f"✅ Book added successfully! ID: {book_id}")
            else:
                print("❌ Failed to add book")

        except ValueError as e:
            print(f"❌ Invalid input: {e}")
        except Exception as e:
            print(f"❌ Error adding book: {e}")

    def search_books(self):
        """Search for books"""
        print("\n🔍 SEARCH BOOKS")
        print("-" * 15)

        try:
            print("Search Options (leave blank to skip):")
            title = input("Book Title: ").strip()
            author = input("Author Name: ").strip()
            category = input("Category: ").strip()
            isbn = input("ISBN: ").strip()

            available_only = input("Available books only? (y/n): ").lower() == "y"

            results = self.db.search_books(
                title=title if title else None,
                author_name=author if author else None,
                category_name=category if category else None,
                isbn=isbn if isbn else None,
                available_only=available_only,
            )

            if results:
                print(f"\n✅ Found {len(results)} books:")
                print("-" * 80)

                for book in results:
                    status = (
                        "✅ Available" if book["is_available"] else "❌ Not Available"
                    )
                    print(f"ID: {book['book_id']} | {book['title']}")
                    print(
                        f"   Author: {book['author_name']} | Category: {book['category_name']}"
                    )
                    print(f"   Year: {book['publication_year']} | Status: {status}")
                    print("-" * 80)
            else:
                print("❌ No books found matching your criteria")

        except Exception as e:
            print(f"❌ Search error: {e}")

    def view_book_details(self):
        """View detailed book information"""
        print("\n📋 BOOK DETAILS")
        print("-" * 15)

        try:
            book_id = int(input("Enter Book ID: "))
            book = self.db.get_book(book_id)

            if book:
                print(f"\n📚 {book['title']}")
                print("=" * 50)
                print(f"ID: {book['book_id']}")
                print(f"ISBN: {book['isbn']}")
                print(f"Author: {book['author_name']}")
                print(f"Category: {book['category_name']}")
                print(f"Publication Year: {book['publication_year']}")
                print(f"Pages: {book['pages'] or 'Not specified'}")
                print(
                    f"Price: ${book['price']:.2f}"
                    if book["price"]
                    else "Price: Not specified"
                )
                print(
                    f"Copies: {book['copies_available']}/{book['total_copies']} available"
                )
                print(f"Added: {book['created_at'].strftime('%Y-%m-%d')}")
                if book["updated_at"]:
                    print(f"Updated: {book['updated_at'].strftime('%Y-%m-%d')}")
            else:
                print("❌ Book not found")

        except ValueError:
            print("❌ Please enter a valid book ID")
        except Exception as e:
            print(f"❌ Error: {e}")

    def add_author(self):
        """Add a new author"""
        print("\n➕ ADD NEW AUTHOR")
        print("-" * 18)

        try:
            first_name = input("First Name: ").strip()
            last_name = input("Last Name: ").strip()

            if not first_name or not last_name:
                print("❌ Both first and last names are required")
                return

            birth_date = input("Birth Date (YYYY-MM-DD, optional): ").strip()
            if birth_date:
                birth_date = datetime.strptime(birth_date, "%Y-%m-%d").date()
            else:
                birth_date = None

            nationality = input("Nationality (optional): ").strip()
            email = input("Email (optional): ").strip()

            author_id = self.db.add_author(
                first_name=first_name,
                last_name=last_name,
                birth_date=birth_date,
                nationality=nationality if nationality else None,
                email=email if email else None,
            )

            if author_id:
                print(f"✅ Author added successfully! ID: {author_id}")
            else:
                print("❌ Failed to add author")

        except ValueError as e:
            print(f"❌ Invalid date format: {e}")
        except Exception as e:
            print(f"❌ Error adding author: {e}")

    def add_category(self):
        """Add a new category"""
        print("\n➕ ADD NEW CATEGORY")
        print("-" * 20)

        try:
            name = input("Category Name: ").strip()
            if not name:
                print("❌ Category name is required")
                return

            description = input("Description (optional): ").strip()

            category_id = self.db.add_category(
                category_name=name, description=description if description else None
            )

            if category_id:
                print(f"✅ Category added successfully! ID: {category_id}")
            else:
                print("❌ Failed to add category")

        except Exception as e:
            print(f"❌ Error adding category: {e}")

    def member_management_menu(self):
        """Member management submenu"""
        while True:
            print("\n👥 MEMBER MANAGEMENT")
            print("-" * 25)

            options = [
                "Add New Member",
                "Search Members",
                "View Member Details",
                "Update Member Info",
                "Member Activity Report",
                "Membership Statistics",
                "Back to Main Menu",
            ]

            for i, option in enumerate(options, 1):
                print(f"{i}. {option}")

            choice = self.get_user_choice(len(options))

            if choice == "exit" or choice == len(options):
                break

            try:
                if choice == 1:
                    self.add_new_member()
                elif choice == 2:
                    self.search_members()
                elif choice == 3:
                    self.view_member_details()
                elif choice == 4:
                    self.update_member_info()
                elif choice == 5:
                    self.member_activity_report()
                elif choice == 6:
                    self.membership_statistics()

            except Exception as e:
                print(f"❌ Error: {e}")
                self.logger.error(f"Member management error: {e}")

    def add_new_member(self):
        """Add a new member"""
        print("\n➕ ADD NEW MEMBER")
        print("-" * 18)

        try:
            first_name = input("First Name: ").strip()
            last_name = input("Last Name: ").strip()
            email = input("Email: ").strip()

            if not all([first_name, last_name, email]):
                print("❌ First name, last name, and email are required")
                return

            phone = input("Phone (optional): ").strip()
            address = input("Address (optional): ").strip()

            birth_date = input("Date of Birth (YYYY-MM-DD, optional): ").strip()
            if birth_date:
                birth_date = datetime.strptime(birth_date, "%Y-%m-%d").date()
            else:
                birth_date = None

            print("\nMembership Types:")
            print("1. Regular (3 books, 14 days)")
            print("2. Premium (7 books, 21 days)")
            print("3. Student (5 books, 14 days)")

            type_choice = int(input("Select membership type (1-3): "))
            membership_types = ["regular", "premium", "student"]

            if 1 <= type_choice <= 3:
                membership_type = membership_types[type_choice - 1]
            else:
                print("❌ Invalid membership type")
                return

            member_id = self.db.add_member(
                first_name=first_name,
                last_name=last_name,
                email=email,
                phone=phone if phone else None,
                address=address if address else None,
                date_of_birth=birth_date,
                membership_type=membership_type,
            )

            if member_id:
                print(f"✅ Member added successfully! ID: {member_id}")
            else:
                print("❌ Failed to add member")

        except ValueError as e:
            print(f"❌ Invalid input: {e}")
        except Exception as e:
            print(f"❌ Error adding member: {e}")

    def run(self):
        """Main application loop"""
        if not self.db:
            print("❌ Database connection failed. Exiting.")
            return

        try:
            while True:
                self.display_main_menu()
                choice = self.get_user_choice(7)

                if choice == "exit":
                    break

                if choice == 1:
                    self.book_management_menu()
                elif choice == 2:
                    self.member_management_menu()
                elif choice == 3:
                    self.borrowing_system_menu()
                elif choice == 4:
                    self.reports_menu()
                elif choice == 5:
                    self.system_admin_menu()
                elif choice == 6:
                    self.help_menu()
                elif choice == 7:
                    break

                input("\nPress Enter to continue...")

        except KeyboardInterrupt:
            print("\n\n👋 Application interrupted by user")
        except Exception as e:
            print(f"❌ Unexpected error: {e}")
            self.logger.error(f"Application error: {e}")
        finally:
            self.cleanup()

    def cleanup(self):
        """Cleanup resources before exit"""
        if self.db:
            self.db.disconnect()

        print("\n👋 Thank you for using the Library Management System!")
        print("📚 Happy Reading!")

    def borrowing_system_menu(self):
        """Borrowing system menu - simplified version"""
        print("\n📋 BORROWING SYSTEM")
        print("-" * 22)
        print("1. Borrow Book")
        print("2. Return Book")
        print("3. View Member's Books")
        print("4. Overdue Books")
        print("5. Back to Main Menu")

        choice = self.get_user_choice(5)

        if choice == 1:
            self.borrow_book_interface()
        elif choice == 2:
            self.return_book_interface()
        # Add other options as needed

    def borrow_book_interface(self):
        """Interface for borrowing books"""
        print("\n📖 BORROW BOOK")
        print("-" * 15)

        try:
            member_id = int(input("Member ID: "))
            book_id = int(input("Book ID: "))
            notes = input("Notes (optional): ").strip()

            result = self.db.borrow_book(
                member_id=member_id, book_id=book_id, notes=notes if notes else None
            )

            if result:
                print(f"✅ Book borrowed successfully!")
                print(f"Borrow ID: {result['borrow_id']}")
                print(f"Due Date: {result['due_date']}")

        except Exception as e:
            print(f"❌ Error: {e}")

    def reports_menu(self):
        """Reports and analytics menu"""
        print("\n📊 REPORTS & ANALYTICS")
        print("-" * 26)
        print("1. Dashboard Statistics")
        print("2. Book Report")
        print("3. Member Activity Report")
        print("4. Financial Report")
        print("5. Back to Main Menu")

        choice = self.get_user_choice(5)

        if choice == 1:
            self.dashboard_stats()
        # Add other report options

    def dashboard_stats(self):
        """Display dashboard statistics"""
        print("\n📊 DASHBOARD STATISTICS")
        print("-" * 30)

        try:
            stats = self.db.get_library_dashboard_stats()

            # Basic stats
            basic = stats.get("basic_stats", {})
            print("📈 LIBRARY OVERVIEW:")
            for key, data in basic.items():
                print(f"   {key.replace('_', ' ').title()}: {data['value']}")

            # Popular books
            popular = stats.get("detailed_stats", {}).get("popular_books", [])
            if popular:
                print(f"\n📚 TOP BOOKS:")
                for book in popular[:5]:
                    print(f"   • {book['name']}: {book['count']} borrows")

        except Exception as e:
            print(f"❌ Error loading statistics: {e}")

    def help_menu(self):
        """Help and information menu"""
        print("\n❓ HELP & INFORMATION")
        print("-" * 25)

        help_text = f"""
🏛️  LIBRARY MANAGEMENT SYSTEM HELP

📖 BOOK MANAGEMENT:
   • Add books, authors, and categories
   • Search and update book information
   • Manage inventory and copies

👥 MEMBER MANAGEMENT:
   • Register new members
   • Update member information
   • View membership statistics

📋 BORROWING SYSTEM:
   • Borrow and return books
   • Track due dates and fines
   • Generate overdue reports

📊 REPORTS:
   • Library statistics and analytics
   • Financial reports
   • Member activity tracking

⚙️  TIPS:
   • Use 'q' or 'exit' to quit at any prompt
   • All dates should be in YYYY-MM-DD format
   • Book ISBNs should be 13 digits

📧 Support: Contact your system administrator
🏛️  Library: {self.config.get('library_settings.library_name')}
        """

        print(help_text)

    def system_admin_menu(self):
        """System administration menu"""
        print("\n⚙️  SYSTEM ADMINISTRATION")
        print("-" * 30)
        print("1. View Configuration")
        print("2. Database Statistics")
        print("3. Export Data")
        print("4. System Information")
        print("5. Back to Main Menu")

        choice = self.get_user_choice(5)

        if choice == 1:
            self.view_configuration()
        elif choice == 4:
            self.system_information()

    def view_configuration(self):
        """View current configuration"""
        print("\n⚙️  CURRENT CONFIGURATION")
        print("-" * 30)

        config_display = {
            "Library Name": self.config.get("library_settings.library_name"),
            "Database Host": self.config.get("database.host"),
            "Database Name": self.config.get("database.database"),
            "Application Version": self.config.get("application.version"),
            "Debug Mode": self.config.get("application.debug_mode"),
        }

        for key, value in config_display.items():
            print(f"{key}: {value}")

    def system_information(self):
        """Display system information"""
        print("\n💻 SYSTEM INFORMATION")
        print("-" * 25)

        print(f"Application: Library Management System")
        print(f"Version: {self.config.get('application.version')}")
        print(f"Python Version: {sys.version.split()[0]}")
        print(f"Database: PostgreSQL")
        print(f"Configuration File: {self.config.config_file}")
        print(f"Log Directory: logs/")


def main():
    """Main entry point"""
    try:
        app = LibraryCLI()
        app.run()
    except Exception as e:
        print(f"❌ Failed to start application: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
