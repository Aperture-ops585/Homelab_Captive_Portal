"""Small approval-only integrations."""


def approve_ntfy(session, _mac, context):
    session.update(
        status="approved",
        token=context.ntfy_token,
        topic_url=context.ntfy_topic_url,
        response_url="",
    )


def approve_github(session, _mac, context):
    session.update(status="approved", token=context.config.get("github_token", ""))


def approve_admin(session, _mac, _context):
    session["status"] = "approved"
