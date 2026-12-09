"""Centralized HTTP API client and token session persistence for RecallBox."""

import json
import os
import requests


DEFAULT_BASE_URL = os.environ.get("RECALLBOX_API_URL", "http://127.0.0.1:8000/api")
DEFAULT_SESSION_FILE = os.path.join(os.path.expanduser("~"), ".recallbox", "session.json")


def _extract_error_message(payload, fallback="Request failed."):
    """Flatten DRF validation dicts/lists or error payloads into a readable message."""
    if payload is None:
        return fallback
    if isinstance(payload, str):
        return payload.strip() or fallback
    if isinstance(payload, list):
        parts = [_extract_error_message(item, "") for item in payload]
        joined = "; ".join(p for p in parts if p)
        return joined or fallback
    if isinstance(payload, dict):
        if "error" in payload:
            return _extract_error_message(payload["error"], fallback)
        if "detail" in payload:
            return _extract_error_message(payload["detail"], fallback)
        if "non_field_errors" in payload:
            return _extract_error_message(payload["non_field_errors"], fallback)
        messages = []
        for key, value in payload.items():
            msg = _extract_error_message(value, "")
            if msg:
                label = str(key).replace("_", " ").capitalize()
                messages.append(f"{label}: {msg}")
        return "\n".join(messages) if messages else fallback
    return fallback


class ApiClient:
    """Thread-safe HTTP client wrapping RecallBox Django REST APIs."""

    def __init__(self, base_url=None, session_file=None, timeout=10):
        self.base_url = (base_url or DEFAULT_BASE_URL).rstrip("/")
        self.session_file = session_file or DEFAULT_SESSION_FILE
        self.timeout = timeout
        self.token = None
        self.user = None
        self._load_session()

    # ------------------------------------------------------------------
    # SESSION PERSISTENCE
    # ------------------------------------------------------------------

    def _load_session(self):
        if not self.session_file or not os.path.exists(self.session_file):
            return
        try:
            with open(self.session_file, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            token = data.get("token")
            user = data.get("user")
            if isinstance(token, str) and token.strip():
                self.token = token.strip()
                self.user = user if isinstance(user, dict) else None
        except (OSError, ValueError, TypeError):
            self.token = None
            self.user = None

    def _save_session(self):
        if not self.session_file or not self.token:
            return
        try:
            parent_dir = os.path.dirname(self.session_file)
            if parent_dir:
                os.makedirs(parent_dir, exist_ok=True)
            with open(self.session_file, "w", encoding="utf-8") as fh:
                json.dump({"token": self.token, "user": self.user}, fh, default=str)
        except OSError:
            pass

    def clear_session(self):
        self.token = None
        self.user = None
        if self.session_file and os.path.exists(self.session_file):
            try:
                os.remove(self.session_file)
            except OSError:
                pass

    @property
    def is_authenticated(self):
        return bool(self.token)

    # ------------------------------------------------------------------
    # CORE HTTP TRANSPORT
    # ------------------------------------------------------------------

    def _headers(self, extra=None):
        headers = {"Accept": "application/json"}
        if self.token:
            headers["Authorization"] = f"Token {self.token}"
        if extra:
            headers.update(extra)
        return headers

    def request(self, method, endpoint, *, params=None, json_data=None, data=None, files=None, auth_required=True):
        """Execute an HTTP request and normalize responses into {'ok': bool, ...}."""
        if auth_required and not self.token:
            return {
                "ok": False,
                "status_code": 401,
                "error": "Please sign in to continue.",
                "auth_error": True,
                "connection_error": False,
            }

        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        try:
            response = requests.request(
                method=method.upper(),
                url=url,
                params=params,
                json=json_data,
                data=data,
                files=files,
                headers=self._headers(),
                timeout=self.timeout,
            )
        except requests.ConnectionError:
            return {
                "ok": False,
                "status_code": 0,
                "error": "Cannot reach the RecallBox backend server. Please ensure the Django server is running.",
                "auth_error": False,
                "connection_error": True,
            }
        except requests.Timeout:
            return {
                "ok": False,
                "status_code": 0,
                "error": "The server took too long to respond. Please try again.",
                "auth_error": False,
                "connection_error": True,
            }
        except requests.RequestException as exc:
            return {
                "ok": False,
                "status_code": 0,
                "error": f"Network error: {exc}",
                "auth_error": False,
                "connection_error": True,
            }

        try:
            payload = response.json() if response.content else {}
        except ValueError:
            payload = {"detail": response.text}

        if 200 <= response.status_code < 300:
            return {
                "ok": True,
                "status_code": response.status_code,
                "data": payload,
            }

        is_auth_error = response.status_code == 401
        if is_auth_error and auth_required:
            self.clear_session()

        return {
            "ok": False,
            "status_code": response.status_code,
            "error": _extract_error_message(payload, f"Server returned error ({response.status_code})."),
            "raw": payload,
            "auth_error": is_auth_error,
            "connection_error": False,
        }

    # ------------------------------------------------------------------
    # AUTHENTICATION & PROFILE ENDPOINTS
    # ------------------------------------------------------------------

    def register(self, username, email, password, full_name=""):
        res = self.request(
            "POST",
            "auth/register/",
            json_data={
                "username": username,
                "email": email,
                "password": password,
                "full_name": full_name,
            },
            auth_required=False,
        )
        if res["ok"]:
            data = res["data"]
            self.token = data.get("token")
            self.user = data.get("user")
            self._save_session()
        return res

    def login(self, identifier, password):
        res = self.request(
            "POST",
            "auth/login/",
            json_data={"identifier": identifier, "password": password},
            auth_required=False,
        )
        if res["ok"]:
            data = res["data"]
            self.token = data.get("token")
            self.user = data.get("user")
            self._save_session()
        return res

    def logout(self):
        res = self.request("POST", "auth/logout/", auth_required=True) if self.token else {"ok": True}
        self.clear_session()
        return res

    def restore_session(self):
        """Validate any persisted token against the backend profile endpoint."""
        if not self.token:
            return {"ok": False, "authenticated": False, "connection_error": False}
        res = self.get_profile()
        if res["ok"]:
            return {"ok": True, "authenticated": True, "user": self.user}
        return {
            "ok": False,
            "authenticated": False,
            "connection_error": res.get("connection_error", False),
            "error": res.get("error", ""),
        }

    def get_profile(self):
        res = self.request("GET", "auth/profile/")
        if res["ok"]:
            user = res["data"].get("user")
            if isinstance(user, dict):
                self.user = user
                self._save_session()
        return res

    def update_profile(self, full_name=None, username=None, email=None, theme=None, reminders_enabled=None):
        payload = {}
        if full_name is not None:
            payload["full_name"] = full_name
        if username is not None:
            payload["username"] = username
        if email is not None:
            payload["email"] = email
        if theme is not None:
            payload["theme"] = theme
        if reminders_enabled is not None:
            payload["reminders_enabled"] = reminders_enabled

        res = self.request("PATCH", "auth/profile/", json_data=payload)
        if res["ok"]:
            user = res["data"].get("user")
            if isinstance(user, dict):
                self.user = user
                self._save_session()
        return res

    def change_password(self, current_password, new_password, confirm_password):
        res = self.request(
            "POST",
            "auth/change-password/",
            json_data={
                "current_password": current_password,
                "new_password": new_password,
                "confirm_password": confirm_password,
            },
        )
        if res["ok"]:
            new_token = res["data"].get("token")
            if new_token:
                self.token = new_token
                self._save_session()
        return res

    # ------------------------------------------------------------------
    # DASHBOARD ENDPOINTS
    # ------------------------------------------------------------------

    def get_dashboard_summary(self):
        return self.request("GET", "dashboard/summary/")

    def get_dashboard_performance(self):
        return self.request("GET", "dashboard/performance/")

    # ------------------------------------------------------------------
    # SUBJECTS & TOPICS CRUD
    # ------------------------------------------------------------------

    def get_subjects(self):
        return self.request("GET", "revision/get-subjects/")

    def add_subject(self, name):
        return self.request("POST", "revision/add-subject/", json_data={"name": name})

    def update_subject(self, subject_id, name):
        return self.request("PATCH", f"revision/update-subject/{int(subject_id)}/", json_data={"name": name})

    def delete_subject(self, subject_id):
        return self.request("DELETE", f"revision/delete-subject/{int(subject_id)}/")

    def get_topics(self, subject_name=None, subject_id=None):
        params = {}
        if subject_id is not None:
            params["subject_id"] = int(subject_id)
        elif subject_name:
            params["subject_name"] = subject_name
        return self.request("GET", "revision/get-topics/", params=params)

    def add_topic(self, subject_name, topic_name, subject_id=None):
        payload = {"subject_name": subject_name, "topic_name": topic_name}
        if subject_id is not None:
            payload["subject_id"] = int(subject_id)
        return self.request("POST", "revision/add-topic/", json_data=payload)

    def update_topic(self, topic_id, topic_name=None, subject_id=None, subject_name=None):
        payload = {}
        if topic_name is not None:
            payload["topic_name"] = topic_name
        if subject_id is not None:
            payload["subject_id"] = int(subject_id)
        if subject_name is not None:
            payload["subject_name"] = subject_name
        return self.request("PATCH", f"revision/update-topic/{int(topic_id)}/", json_data=payload)

    def delete_topic(self, topic_id):
        return self.request("DELETE", f"revision/delete-topic/{int(topic_id)}/")

    # ------------------------------------------------------------------
    # CASE A: NOTES PDF UPLOAD, GENERATION & COMMON QUESTION REPOSITORY
    # ------------------------------------------------------------------

    def _upload_pdf(self, endpoint, pdf_path, extra_data=None):
        if not pdf_path or not os.path.isfile(pdf_path):
            return {
                "ok": False,
                "status_code": 400,
                "error": "The selected PDF file could not be found.",
                "auth_error": False,
                "connection_error": False,
            }
        filename = os.path.basename(pdf_path)
        with open(pdf_path, "rb") as fh:
            return self.request(
                "POST",
                endpoint,
                data=extra_data or {},
                files={"file": (filename, fh, "application/pdf")},
            )

    def upload_notes_pdf(self, pdf_path, use_ocr=False):
        return self._upload_pdf(
            "question-bank/upload-notes-pdf/",
            pdf_path,
            extra_data={"use_ocr": "true" if use_ocr else "false"},
        )

    def get_documents(self, doc_kind=None):
        params = {"doc_kind": doc_kind} if doc_kind else None
        return self.request("GET", "question-bank/documents/", params=params)

    def get_document(self, document_id):
        return self.request("GET", f"question-bank/documents/{int(document_id)}/")

    def delete_document(self, document_id):
        return self.request("DELETE", f"question-bank/documents/{int(document_id)}/")

    def generate_questions(
        self,
        *,
        document_id=None,
        source_text="",
        source_name="",
        subject="General",
        topic="General",
        count=6,
        question_types=None,
        difficulty="Mixed",
        source_page=None,
    ):
        payload = {
            "subject": subject,
            "topic": topic,
            "count": int(count),
            "question_types": question_types or ["MCQ", "True/False"],
            "difficulty": difficulty,
        }
        if document_id is not None:
            payload["document_id"] = int(document_id)
        if source_text:
            payload["source_text"] = source_text
        if source_name:
            payload["source_name"] = source_name
        if source_page is not None:
            payload["source_page"] = int(source_page)
        return self.request("POST", "question-bank/generate/", json_data=payload)

    def update_generation_preview(self, generation_id, generated_questions):
        return self.request(
            "PUT",
            f"question-bank/generations/{int(generation_id)}/",
            json_data={"generated_questions": generated_questions},
        )

    def save_generated_questions(
        self,
        questions,
        generation_id=None,
        document_id=None,
        bank_id=None,
        bank_name=None,
    ):
        payload = {"questions": questions}
        if generation_id is not None:
            payload["generation_id"] = int(generation_id)
        if document_id is not None:
            payload["document_id"] = int(document_id)
        if bank_id is not None:
            payload["bank_id"] = int(bank_id)
        if bank_name:
            payload["bank_name"] = bank_name
        return self.request("POST", "question-bank/save-generated/", json_data=payload)

    def get_questions(
        self,
        *,
        search=None,
        subject=None,
        topic=None,
        topic_id=None,
        question_type=None,
        difficulty=None,
        source_type=None,
        unassigned=False,
        sort_by="recent",
    ):
        params = {}
        if search:
            params["search"] = search
        if subject and subject != "All Subjects":
            params["subject"] = subject
        if topic and topic != "All Topics":
            params["topic"] = topic
        if topic_id is not None:
            params["topic_id"] = int(topic_id)
        if question_type and question_type != "All Types":
            params["question_type"] = question_type
        if difficulty and difficulty != "All Levels":
            params["difficulty"] = difficulty
        if source_type and source_type != "All Sources":
            params["source_type"] = source_type
        if unassigned:
            params["unassigned"] = "true"
        if sort_by:
            params["sort_by"] = sort_by
        return self.request("GET", "question-bank/questions/", params=params)

    def create_question(self, payload):
        return self.request("POST", "question-bank/questions/", json_data=payload)

    def update_question(self, question_id, payload):
        return self.request("PATCH", f"question-bank/questions/{int(question_id)}/", json_data=payload)

    def delete_question(self, question_id):
        return self.request("DELETE", f"question-bank/questions/{int(question_id)}/")

    # ------------------------------------------------------------------
    # CASE B: QUESTION BANK PDF UPLOAD, BANKS & REVISION QUESTION FETCH
    # ------------------------------------------------------------------

    def upload_qb_pdf(self, pdf_path, topic_id=None):
        extra = {"topic_id": str(int(topic_id))} if topic_id is not None else {}
        return self._upload_pdf("revision/upload-qb-pdf/", pdf_path, extra_data=extra)

    def get_question_banks(self, topic_id=None):
        params = {"topic_id": int(topic_id)} if topic_id is not None else None
        return self.request("GET", "revision/get-banks/", params=params)

    def create_question_bank(self, topic_id, bank_name, document_id=None, source_kind="EXTRACTED_QB"):
        payload = {
            "topic_id": int(topic_id),
            "bank_name": bank_name,
            "source_kind": source_kind,
        }
        if document_id is not None:
            payload["document_id"] = int(document_id)
        return self.request("POST", "revision/create-bank/", json_data=payload)

    def get_bank_questions(self, bank_id):
        return self.request("GET", "revision/get-bank-questions/", params={"bank_id": int(bank_id)})

    def delete_question_bank(self, bank_id):
        return self.request("DELETE", f"revision/delete-bank/{int(bank_id)}/")

    def save_bank_questions(self, bank_id, questions, document_id=None):
        payload = {"bank_id": int(bank_id), "questions": questions}
        if document_id is not None:
            payload["document_id"] = int(document_id)
        return self.request("POST", "revision/save-questions/", json_data=payload)

    def get_revision_questions(
        self,
        *,
        topic_id=None,
        topic_ids=None,
        unassigned=False,
        subject_name=None,
        all_questions=False,
    ):
        params = {}
        if topic_ids:
            params["topic_ids"] = ",".join(str(int(t)) for t in topic_ids)
        elif topic_id is not None:
            params["topic_id"] = int(topic_id)
        elif unassigned:
            params["unassigned"] = "true"
        elif subject_name:
            params["subject_name"] = subject_name
        elif all_questions:
            params["all"] = "true"
        return self.request("GET", "revision/get-questions/", params=params)

    # ------------------------------------------------------------------
    # REVISION SESSIONS, SCHEDULING, NOTIFICATIONS, HISTORY & ANALYTICS
    # ------------------------------------------------------------------

    def start_revision_session(self, session_mode, topic_id=None, topic_ids=None, subject_name=None):
        payload = {"session_mode": session_mode}
        if topic_id is not None:
            payload["topic_id"] = int(topic_id)
        if topic_ids is not None:
            payload["topic_ids"] = [int(tid) for tid in topic_ids]
        if subject_name:
            payload["subject_name"] = subject_name
        return self.request("POST", "revision/start-session/", json_data=payload)

    def save_answer_attempt(self, session_id, question_id, selected_answer, time_taken):
        return self.request(
            "POST",
            "revision/save-answer/",
            json_data={
                "session": int(session_id),
                "question": int(question_id),
                "selected_answer": selected_answer,
                "time_taken": float(time_taken),
            },
        )

    def complete_revision_session(self, session_id):
        return self.request(
            "POST",
            "revision/complete-session/",
            json_data={"session_id": int(session_id)},
        )

    def get_smart_revision_topics(self):
        return self.request("GET", "revision/smart-revision-topics/")

    def get_revision_schedule(self):
        return self.request("GET", "revision/revision-schedule/")

    def get_revision_notifications(self):
        return self.request("GET", "revision/notifications/")

    def get_revision_history(self):
        return self.request("GET", "revision/revision-history/")

    def get_revision_session_details(self, session_id):
        return self.request(
            "GET",
            "revision/session-details/",
            params={"session_id": int(session_id)},
        )

    def get_revision_analytics(self):
        return self.request("GET", "revision/analytics/")

    def get_topic_performance(self, topic_id):
        return self.request(
            "GET",
            "revision/topic-performance/",
            params={"topic_id": int(topic_id)},
        )
