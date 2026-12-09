import requests

BASE_URL = "http://127.0.0.1:8000/api/revision/"


def start_revision_session(user_id, topic_id, session_mode, topic_ids=None, subject_name=None):

    url = BASE_URL + "start-session/"

    data = {
        "user_id": user_id,
        "topic_id": topic_id,
        "status": "IN_PROGRESS",
        "session_mode": session_mode
    }
    if topic_ids is not None:
        data["topic_ids"] = topic_ids
    if subject_name is not None:
        data["subject_name"] = subject_name

    try:
        response = requests.post(url, json=data, timeout=10)

        if response.status_code == 201:
            return response.json()

        try:
            return {"error": response.json()}
        except ValueError:
            return {"error": response.text}

    except requests.RequestException as error:
        return {"error": str(error)}


def save_questions(questions, bank_id):

    url = BASE_URL + "save-questions/"

    data = {
        "bank_id": bank_id,
        "questions": questions
    }

    try:
        response = requests.post(
            url,
            json=data,
            timeout=10
        )

        if response.status_code == 201:
            return response.json()

        try:
            return {"error": response.json()}
        except ValueError:
            return {"error": response.text}

    except requests.RequestException as error:
        return {"error": str(error)}


def create_question_bank(topic_id, bank_name):

    url = BASE_URL + "create-bank/"

    data = {
        "topic_id": topic_id,
        "bank_name": bank_name
    }

    try:
        response = requests.post(
            url,
            json=data,
            timeout=10
        )

        if response.status_code == 201:
            return response.json()

        try:
            return {"error": response.json()}
        except ValueError:
            return {"error": response.text}

    except requests.RequestException as error:
        return {"error": str(error)}

def get_question_banks(topic_id):

    url = BASE_URL + "get-banks/"

    params = {
        "topic_id": topic_id
    }

    try:
        response = requests.get(
            url,
            params=params,
            timeout=10
        )

        if response.status_code == 200:
            return response.json()

        try:
            return {"error": response.json()}
        except ValueError:
            return {"error": response.text}

    except requests.RequestException as error:
        return {"error": str(error)}

    
def get_questions(topic_id=None, user_id=None, topic_ids=None):

    url = BASE_URL + "get-questions/"

    params = {}
    if topic_ids:
        params["topic_ids"] = ",".join(str(tid) for tid in topic_ids)
    elif topic_id is not None:
        params["topic_id"] = topic_id
    if user_id is not None:
        params["user_id"] = user_id

    try:
        response = requests.get(
            url,
            params=params,
            timeout=10
        )

        if response.status_code == 200:
            return response.json()

        try:
            return {"error": response.json()}
        except ValueError:
            return {"error": response.text}

    except requests.RequestException as error:
        return {"error": str(error)}

def save_answer_attempt(user_id, session_id, question_id, selected_answer, time_taken):

    url = BASE_URL + "save-answer/"

    data = {
        "user_id": user_id,
        "session": session_id,
        "question": question_id,
        "selected_answer": selected_answer,
        "time_taken": time_taken
    }

    try:
        response = requests.post(
            url,
            json=data,
            timeout=10
        )

        if response.status_code == 201:
            return response.json()

        try:
            return {"error": response.json()}
        except ValueError:
            return {"error": response.text}

    except requests.RequestException as error:
        return {"error": str(error)}


def complete_revision_session(session_id):
    url = BASE_URL + "complete-session/"

    data = {
        "session_id": session_id
    }

    try:
        response = requests.post(url, json=data, timeout=10)

        if response.status_code == 200:
            return response.json()

        try:
            return {"error": response.json()}
        except ValueError:
            return {"error": response.text}

    except requests.RequestException as error:
        return {"error": str(error)}
    


# ---------------- SUBJECT AND TOPIC APIs ----------------

def add_revision_topic(user_id, subject_name, topic_name):

    url = BASE_URL + "add-topic/"

    data = {
        "user_id": user_id,
        "subject_name": subject_name,
        "topic_name": topic_name
    }

    try:
        response = requests.post(url, json=data, timeout=10)

        if response.status_code == 201:
            return response.json()

        return {"error": response.json()}

    except requests.RequestException as error:
        return {"error": str(error)}


def get_revision_subjects(user_id):

    url = BASE_URL + "get-subjects/"

    try:
        response = requests.get(
            url,
            params={"user_id": user_id},
            timeout=10
        )

        if response.status_code == 200:
            return response.json()

        return {"error": response.json()}

    except requests.RequestException as error:
        return {"error": str(error)}


def get_revision_topics(user_id, subject_name):

    url = BASE_URL + "get-topics/"

    params = {
        "user_id": user_id,
        "subject_name": subject_name
    }

    try:
        response = requests.get(
            url,
            params=params,
            timeout=10
        )

        if response.status_code == 200:
            return response.json()

        return {"error": response.json()}

    except requests.RequestException as error:
        return {"error": str(error)}


def delete_revision_topic(topic_id):

    url = BASE_URL + f"delete-topic/{topic_id}/"

    try:
        response = requests.delete(url, timeout=10)

        if response.status_code == 200:
            return response.json()

        return {"error": response.json()}

    except requests.RequestException as error:
        return {"error": str(error)}


def get_bank_questions(bank_id):

    url = BASE_URL + "get-bank-questions/"

    try:
        response = requests.get(
            url,
            params={"bank_id": bank_id},
            timeout=10
        )

        if response.status_code == 200:
            return response.json()

        try:
            return {"error": response.json()}
        except ValueError:
            return {"error": response.text}

    except requests.RequestException as error:
        return {"error": str(error)}


def update_question(question_id, data):

    url = BASE_URL + f"update-question/{question_id}/"

    try:
        response = requests.put(
            url,
            json=data,
            timeout=10
        )

        if response.status_code == 200:
            return response.json()

        try:
            return {"error": response.json()}
        except ValueError:
            return {"error": response.text}

    except requests.RequestException as error:
        return {"error": str(error)}

def get_topic_details(topic_id):

    subjects_result = get_revision_subjects(1)

    if isinstance(subjects_result, dict) and "error" in subjects_result:
        return None

    subjects = subjects_result.get("subjects", [])

    for subject in subjects:

        topics_result = get_revision_topics(1, subject)

        if isinstance(topics_result, dict) and "error" in topics_result:
            continue

        topics = topics_result.get("topics", [])

        for topic in topics:

            if str(topic["revision_topic_id"]) == str(topic_id):
                return topic

    return None


# ---------------- REVISION HISTORY API ----------------

def get_revision_history(user_id):

    url = BASE_URL + "revision-history/"

    params = {
        "user_id": user_id
    }

    try:
        response = requests.get(
            url,
            params=params,
            timeout=10
        )

        if response.status_code == 200:
            return response.json()

        try:
            return {"error": response.json()}
        except ValueError:
            return {"error": response.text}

    except requests.RequestException as error:
        return {"error": str(error)}


# Get details of a revision session
def get_revision_session_details(session_id):
    url = BASE_URL + "session-details/"
    params = {"session_id": session_id}

    try:
        response = requests.get(url, params=params, timeout=10)

        if response.status_code == 200:
            return response.json()

        try:
            return {"error": response.json()}
        except ValueError:
            return {"error": response.text}

    except requests.RequestException as error:
        return {"error": str(error)}


def get_topic_performance(user_id, topic_id):

    url = BASE_URL + "topic-performance/"

    params = {
        "user_id": user_id,
        "topic_id": topic_id
    }

    try:
        response = requests.get(
            url,
            params=params,
            timeout=10
        )

        if response.status_code == 200:
            return response.json()

        return {"error": response.json()}

    except requests.RequestException as error:
        return {"error": str(error)}


# ---------------- SMART REVISION API ----------------

def get_smart_revision_topics(user_id):

    url = BASE_URL + "smart-revision-topics/"

    params = {
        "user_id": user_id
    }

    try:
        response = requests.get(
            url,
            params=params,
            timeout=10
        )

        if response.status_code == 200:
            return response.json()

        try:
            return {"error": response.json()}

        except ValueError:
            return {"error": response.text}

    except requests.RequestException as error:
        return {"error": str(error)}



# ---------------- REVISION SCHEDULE API ----------------

def get_revision_schedule(user_id):

    url = BASE_URL + "revision-schedule/"

    params = {
        "user_id": user_id
    }

    try:
        response = requests.get(
            url,
            params=params,
            timeout=10
        )

        if response.status_code == 200:
            return response.json()

        try:
            return {"error": response.json()}
        except ValueError:
            return {"error": response.text}

    except requests.RequestException as error:
        return {"error": str(error)}


# ---------------- ANALYTICS & NOTIFICATIONS API ----------------

def get_analytics_dashboard(user_id):

    url = BASE_URL + "analytics/"

    try:
        response = requests.get(
            url,
            params={"user_id": user_id},
            timeout=10
        )

        if response.status_code == 200:
            return response.json()

        try:
            return {"error": response.json()}
        except ValueError:
            return {"error": response.text}

    except requests.RequestException as error:
        return {"error": str(error)}


def get_revision_notifications(user_id):

    url = BASE_URL + "notifications/"

    try:
        response = requests.get(
            url,
            params={"user_id": user_id},
            timeout=10
        )

        if response.status_code == 200:
            return response.json()

        try:
            return {"error": response.json()}
        except ValueError:
            return {"error": response.text}

    except requests.RequestException as error:
        return {"error": str(error)}


def delete_question_bank(bank_id):

    url = BASE_URL + f"delete-bank/{bank_id}/"

    try:
        response = requests.delete(url, timeout=10)

        if response.status_code == 200:
            return response.json()

        try:
            return {"error": response.json()}
        except ValueError:
            return {"error": response.text}

    except requests.RequestException as error:
        return {"error": str(error)}


def delete_question(question_id):

    url = BASE_URL + f"delete-question/{question_id}/"

    try:
        response = requests.delete(url, timeout=10)

        if response.status_code == 200:
            return response.json()

        try:
            return {"error": response.json()}
        except ValueError:
            return {"error": response.text}

    except requests.RequestException as error:
        return {"error": str(error)}