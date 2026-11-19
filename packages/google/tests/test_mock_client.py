import pytest
from replypilot_google import (
    MockGoogleBusinessProfileClient,
    GoogleAuthError,
    GoogleNotFoundError,
    GoogleRateLimitError,
)

def test_oauth_and_refresh_flow():
    client = MockGoogleBusinessProfileClient()
    oauth_url = client.get_oauth_url(state="xyz123", redirect_uri="https://api.example.com/callback")
    assert "https://accounts.google.com" in oauth_url
    assert "state=xyz123" in oauth_url

    tokens = client.exchange_code(code="test_code_123", redirect_uri="https://api.example.com/callback")
    assert "access_token" in tokens
    assert "refresh_token" in tokens

    refreshed = client.refresh_token(tokens["refresh_token"])
    assert "access_token" in refreshed

    with pytest.raises(GoogleAuthError):
        client.exchange_code(code="invalid_code", redirect_uri="https://api.example.com/callback")

    with pytest.raises(GoogleAuthError):
        client.refresh_token(refresh_token="expired_token_abc")

def test_accounts_and_locations_listing():
    client = MockGoogleBusinessProfileClient()
    accounts = client.list_accounts(access_token="valid_token")
    assert len(accounts) >= 2

    locations = client.list_locations(access_token="valid_token", account_id="accounts/1001")
    assert len(locations["locations"]) == 2
    assert locations["totalSize"] == 2

def test_c1_c14_reviews_seeded():
    client = MockGoogleBusinessProfileClient()
    result = client.list_reviews(
        access_token="valid_token",
        account_id="accounts/1001",
        location_id="locations/loc-downtown",
        page_size=50,
    )
    reviews = result["reviews"]
    assert len(reviews) == 14

    case_codes = {r.get("caseCode") for r in reviews}
    for i in range(1, 15):
        assert f"C{i}" in case_codes

def test_review_reply_lifecycle():
    client = MockGoogleBusinessProfileClient()
    account_id = "accounts/1001"
    location_id = "locations/loc-downtown"
    review_id = "c1-positive-praise"

    # Fetch initial review (no reply)
    review = client.get_review(
        access_token="valid_token",
        account_id=account_id,
        location_id=location_id,
        review_id=review_id,
    )
    assert "reviewReply" not in review

    # Add reply
    reply = client.update_reply(
        access_token="valid_token",
        account_id=account_id,
        location_id=location_id,
        review_id=review_id,
        reply_text="Thank you so much Sarah! It was our pleasure.",
    )
    assert reply["comment"] == "Thank you so much Sarah! It was our pleasure."

    # Verify review now includes reply
    updated_rev = client.get_review(
        access_token="valid_token",
        account_id=account_id,
        location_id=location_id,
        review_id=review_id,
    )
    assert "reviewReply" in updated_rev
    assert updated_rev["reviewReply"]["comment"] == "Thank you so much Sarah! It was our pleasure."

    # Delete reply
    deleted = client.delete_reply(
        access_token="valid_token",
        account_id=account_id,
        location_id=location_id,
        review_id=review_id,
    )
    assert deleted is True

    # Verify reply is removed
    cleared_rev = client.get_review(
        access_token="valid_token",
        account_id=account_id,
        location_id=location_id,
        review_id=review_id,
    )
    assert "reviewReply" not in cleared_rev

def test_rate_limiting():
    client = MockGoogleBusinessProfileClient(rate_limit_after=2)
    client.list_accounts("token")
    client.list_accounts("token")
    with pytest.raises(GoogleRateLimitError):
        client.list_accounts("token")

def test_pubsub_notifications_setup():
    client = MockGoogleBusinessProfileClient()
    setting = client.setup_pubsub_notifications(
        access_token="valid_token",
        account_id="accounts/1001",
        topic_name="projects/test-proj/topics/gbp-events",
    )
    assert setting["pubsubTopic"] == "projects/test-proj/topics/gbp-events"
    assert "NEW_REVIEW" in setting["notificationTypes"]
