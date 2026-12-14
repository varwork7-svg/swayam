"""Purge all test data from SWAYAM database except the designated production admin account.

Preserves:
- Admin User (email: admin@swayam.org, phone: +919999900001)
- Admin's UserCredential (password hash)

Deletes:
- All other users (citizens, volunteers, test admins)
- All user credentials for deleted users
- All emergency contacts
- All volunteer profiles
- All incidents and incident assignments
- All incident media and on-disk uploaded incident files
- All notifications
- All device tokens
- All SMS logs
- All admin audit logs
"""
from __future__ import annotations

import os
import shutil
import sys
import uuid
from pathlib import Path

# Add backend directory to sys.path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from sqlalchemy import func
from app.db.session import SessionLocal
from app.models.assignment import IncidentAssignment
from app.models.audit_log import AdminAuditLog
from app.models.credential import UserCredential
from app.models.device_token import DeviceToken
from app.models.incident import Incident
from app.models.media import IncidentMedia
from app.models.notification import Notification
from app.models.sms_log import SMSLog
from app.models.user import EmergencyContact, User
from app.models.volunteer import Volunteer


PRESERVED_EMAIL = "admin@swayam.org"
PRESERVED_PHONE = "+919999900001"


def purge_test_data() -> None:
    db = SessionLocal()
    try:
        print("=" * 60)
        print("SWAYAM DATABASE TEST DATA PURGE UTILITY")
        print("=" * 60)

        # 1. Locate Preserved Admin
        admin_user = (
            db.query(User)
            .filter((User.email == PRESERVED_EMAIL) | (User.phone_number == PRESERVED_PHONE))
            .first()
        )
        if not admin_user:
            raise RuntimeError(
                f"ERROR: Preserved administrator with email '{PRESERVED_EMAIL}' "
                f"or phone '{PRESERVED_PHONE}' not found in database! Aborting purge."
            )

        admin_id = admin_user.id
        print(f"Preserving Administrator Account: {admin_user.full_name}")
        print(f" - ID:    {admin_id}")
        print(f" - Email: {admin_user.email}")
        print(f" - Phone: {admin_user.phone_number}")
        print("-" * 60)

        # 2. Pre-purge inventory
        print("Pre-Purge Record Counts:")
        print(f" - Users:               {db.query(User).count()}")
        print(f" - User Credentials:    {db.query(UserCredential).count()}")
        print(f" - Emergency Contacts:  {db.query(EmergencyContact).count()}")
        print(f" - Volunteers:          {db.query(Volunteer).count()}")
        print(f" - Incidents:           {db.query(Incident).count()}")
        print(f" - Assignments:         {db.query(IncidentAssignment).count()}")
        print(f" - Incident Media:      {db.query(IncidentMedia).count()}")
        print(f" - Notifications:       {db.query(Notification).count()}")
        print(f" - Device Tokens:       {db.query(DeviceToken).count()}")
        print(f" - SMS Logs:            {db.query(SMSLog).count()}")
        print(f" - Admin Audit Logs:    {db.query(AdminAuditLog).count()}")
        print("-" * 60)

        # 3. Perform Deletions in Transaction
        print("Executing purge within atomic transaction...")

        del_audit = db.query(AdminAuditLog).delete(synchronize_session=False)
        print(f" Deleted {del_audit} admin audit logs.")

        del_sms = db.query(SMSLog).delete(synchronize_session=False)
        print(f" Deleted {del_sms} SMS logs.")

        del_notifs = db.query(Notification).delete(synchronize_session=False)
        print(f" Deleted {del_notifs} notifications.")

        del_media = db.query(IncidentMedia).delete(synchronize_session=False)
        print(f" Deleted {del_media} incident media entries.")

        del_assign = db.query(IncidentAssignment).delete(synchronize_session=False)
        print(f" Deleted {del_assign} incident assignments.")

        del_incidents = db.query(Incident).delete(synchronize_session=False)
        print(f" Deleted {del_incidents} incidents.")

        del_volunteers = db.query(Volunteer).delete(synchronize_session=False)
        print(f" Deleted {del_volunteers} volunteer fleet profiles.")

        del_contacts = db.query(EmergencyContact).delete(synchronize_session=False)
        print(f" Deleted {del_contacts} emergency contacts.")

        del_tokens = db.query(DeviceToken).delete(synchronize_session=False)
        print(f" Deleted {del_tokens} device tokens.")

        del_creds = (
            db.query(UserCredential)
            .filter(UserCredential.user_id != admin_id)
            .delete(synchronize_session=False)
        )
        print(f" Deleted {del_creds} user credentials (preserved admin credential).")

        del_users = (
            db.query(User)
            .filter(User.id != admin_id)
            .delete(synchronize_session=False)
        )
        print(f" Deleted {del_users} users (preserved admin user).")

        db.commit()
        print("Database transaction successfully committed!")
        print("-" * 60)

        # 4. Clean up physical incident upload files on disk
        uploads_dir = backend_dir / "uploads" / "incidents"
        purged_files = 0
        if uploads_dir.exists():
            for item in uploads_dir.iterdir():
                if item.is_file() and not item.name.startswith("."):
                    try:
                        item.unlink()
                        purged_files += 1
                    except Exception as e:
                        print(f" Warning: Failed to remove file {item.name}: {e}")
        print(f"Cleaned {purged_files} uploaded incident file(s) from {uploads_dir}")
        print("-" * 60)

        # 5. Post-purge verification
        print("Post-Purge Verification:")
        print(f" - Users:               {db.query(User).count()} (Preserved Admin only)")
        print(f" - User Credentials:    {db.query(UserCredential).count()} (Preserved Admin only)")
        print(f" - Emergency Contacts:  {db.query(EmergencyContact).count()}")
        print(f" - Volunteers:          {db.query(Volunteer).count()}")
        print(f" - Incidents:           {db.query(Incident).count()}")
        print(f" - Assignments:         {db.query(IncidentAssignment).count()}")
        print(f" - Incident Media:      {db.query(IncidentMedia).count()}")
        print(f" - Notifications:       {db.query(Notification).count()}")
        print(f" - Device Tokens:       {db.query(DeviceToken).count()}")
        print(f" - SMS Logs:            {db.query(SMSLog).count()}")
        print(f" - Admin Audit Logs:    {db.query(AdminAuditLog).count()}")
        print("=" * 60)
        print("PURGE COMPLETE! SWAYAM is now clean and ready for manual physical tests.")
        print("=" * 60)

    except Exception as exc:
        db.rollback()
        print(f"ERROR: Purge encountered an exception and was rolled back: {exc}", file=sys.stderr)
        raise
    finally:
        db.close()


if __name__ == "__main__":
    purge_test_data()

