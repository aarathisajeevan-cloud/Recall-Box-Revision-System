"""
Service layer for User Profile Management.
Encapsulates validation rules and profile operations.
"""

import re
from revision_api.database import (
    get_user_by_id,
    update_user_profile,
    update_user_username,
    change_user_password,
    clear_current_session,
    get_current_session
)


def validate_profile_data(full_name, username, email):
    """
    Validate profile input fields.
    Returns: (is_valid: bool, error_message: str or None)
    """
    full_name = full_name.strip() if full_name else ""
    username = username.strip() if username else ""
    email = email.strip() if email else ""

    if not full_name:
        return False, "Full Name cannot be empty."

    if len(full_name) < 2:
        return False, "Full Name must contain at least 2 characters."

    if not username:
        return False, "Username cannot be empty."

    if len(username) < 3:
        return False, "Username must contain at least 3 characters."

    if not re.match(r'^[a-zA-Z0-9_.-]+$', username):
        return False, "Username may only contain letters, numbers, underscores, and hyphens."

    if not email:
        return False, "Email address cannot be empty."

    email_regex = r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$'
    if not re.match(email_regex, email):
        return False, "Please provide a valid email address (e.g., user@example.com)."

    return True, None


def validate_password_change(current_password, new_password, confirm_password):
    """
    Validate password change fields.
    Returns: (is_valid: bool, error_message: str or None)
    """
    if not current_password:
        return False, "Current password is required."

    if not new_password:
        return False, "New password cannot be empty."

    if len(new_password) < 8:
        return False, "New password must be at least 8 characters long."

    if new_password != confirm_password:
        return False, "New password and confirmation password do not match."

    if current_password == new_password:
        return False, "New password cannot be identical to your current password."

    return True, None


def get_profile(user_id):
    """Fetch user profile information."""
    return get_user_by_id(user_id)


def validate_username(username):
    """
    Validate student username format and length.
    Returns: (is_valid: bool, error_message: str or None)
    """
    username = username.strip() if username else ""
    if not username:
        return False, "Username cannot be empty."

    if len(username) < 3:
        return False, "Username must contain at least 3 characters."

    if len(username) > 25:
        return False, "Username cannot exceed 25 characters."

    if not re.match(r'^[a-zA-Z0-9_.-]+$', username):
        return False, "Username may only contain letters, numbers, underscores, and hyphens."

    return True, None


def update_username(user_id, new_username):
    """Validate and update student username."""
    is_valid, err = validate_username(new_username)
    if not is_valid:
        return False, err

    return update_user_username(user_id, new_username.strip())


def update_profile(user_id, full_name, username, email):
    """Validate and update user profile."""
    is_valid, err = validate_profile_data(full_name, username, email)
    if not is_valid:
        return False, err

    return update_user_profile(user_id, full_name, username, email)


def update_password(user_id, current_password, new_password, confirm_password):
    """Validate and update user password."""
    is_valid, err = validate_password_change(current_password, new_password, confirm_password)
    if not is_valid:
        return False, err

    return change_user_password(user_id, current_password, new_password)


def perform_logout():
    """Clear active user session."""
    clear_current_session()

