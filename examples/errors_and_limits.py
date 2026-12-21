"""Every error is its own exception, and every answer says what is left of your limits."""

from harness_racing import APIError, Client, NotFoundError, QuotaExceededError, UpgradeRequiredError

with Client(max_retries=3, timeout=20) as hr:
    try:
        hr.stats.race_speed("hr_rc_7kq2wm9fx")
    except UpgradeRequiredError as e:
        print(f"Speed figures are on the {e.plan_needed} plan: https://harnessracingapi.com/pricing")
    except NotFoundError:
        print("No such race.")
    except QuotaExceededError as e:
        print(f"Today's calls are spent; more on {e.plan_needed}.")
    except APIError as e:
        print(f"{e.code}: {e} (see {e.docs})")

    hr.account.usage()
    limit = hr.last_rate_limit
    print(f"Calls left this minute: {limit.remaining}, today: {limit.quota_remaining}")
