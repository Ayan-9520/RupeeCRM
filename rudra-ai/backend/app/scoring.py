from app.models import Lead


def score_lead(lead: Lead) -> tuple[str, int]:
    points = 10
    if lead.monthly_income >= 50000:
        points += 30
    elif lead.monthly_income >= 25000:
        points += 15
    if lead.loan_amount >= 1000000:
        points += 20
    elif lead.loan_amount >= 300000:
        points += 10
    if lead.consent and not lead.opt_out:
        points += 20
    if lead.city:
        points += 10
    if lead.phone:
        points += 10
    if points >= 70:
        return "hot", points
    if points >= 40:
        return "warm", points
    return "cold", points
