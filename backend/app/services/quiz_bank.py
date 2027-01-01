"""Academy quizzes. Answers stay on the server; each attempt shuffles option order.

Course slugs, titles, badges and points mirror src/lib/courses.ts.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets

from app.core.config import settings

PASS_PERCENT = 70

# (question, options, correct_index, explanation)
Q = tuple[str, list[str], int, str]


def _quiz(title: str, badge: str, points: int, questions: list[Q]) -> dict:
    return {"title": title, "badge": badge, "points": points, "questions": questions}


QUIZZES: dict[str, dict] = {
    "personal-loan-pro": _quiz("Personal Loan Pro", "PL Certified", 250, [
        ("A personal loan is usually:", ["Secured by a house", "Unsecured, so income and credit history matter", "Issued only against gold", "A credit card limit"], 1, "No property is mortgaged. The lender studies income, obligations, and repayment history."),
        ("Before moving a personal loan file, the first useful check is:", ["The customer's favourite colour", "City, employment, and monthly income", "Social media followers", "Car model"], 1, "These basics decide whether the enquiry can go to a lender at all."),
        ("FOIR is used to see:", ["The property tax", "How much of monthly income already goes to fixed obligations", "The GST rate", "The DSA commission"], 1, "FOIR compares existing EMIs and fixed obligations with income."),
        ("Salary slips and the salary-credit bank statement mainly prove:", ["Property ownership", "Income and salary stability", "Vehicle insurance", "GST turnover"], 1, "Lenders match declared salary with credits in the bank."),
        ("If a customer already pays several EMIs, you should:", ["Hide the EMIs", "Record the obligations and let the lender assess capacity", "Promise a higher amount", "Ask them to close cards first without checking"], 1, "Hidden obligations lead to rejection later. Record them."),
        ("Many loan applications in a few days can:", ["Always improve the score", "Create hard enquiries that lenders notice", "Guarantee approval", "Remove old EMIs"], 1, "Each application can trigger a hard enquiry. Do not spray applications."),
        ("A customer asks for a guaranteed rate. You should:", ["Promise the lowest rate", "Say the lender sets the rate after assessing the file", "Invent a rate", "Ask for a fee to lock the rate"], 1, "RupeeDial and the partner do not set the lender's final rate."),
        ("KYC for a personal loan usually starts with:", ["A gym bill only", "PAN, identity, address, and income papers", "A property title", "An export invoice"], 1, "Identity and income papers come before lender login."),
        ("RupeeDial's role on a personal loan enquiry is to:", ["Sanction the loan", "Capture the requirement and route a complete file", "Print currency", "Replace the lender"], 1, "The lender decides sanction. The desk keeps the file complete."),
        ("If documents look altered, you should:", ["Upload them anyway", "Stop and report the file", "Edit the PDF", "Ask the customer for cash"], 1, "Suspected forgery is never processed."),
    ]),
    "home-loan-expert": _quiz("Home Loan Expert", "HL Certified", 400, [
        ("A home loan file should first confirm:", ["Paint colour", "Whether the property is ready, resale, or under construction", "The builder's Instagram", "The DSA's target"], 1, "Ready, resale, and construction files follow different disbursal steps."),
        ("Legal verification on a home loan mainly checks:", ["Furniture quality", "Whether the title can be mortgaged", "School ranking", "Interior design"], 1, "The lender's lawyer checks the title chain."),
        ("Technical valuation mainly checks:", ["The borrower's hobbies", "Property condition, stage, and market value", "CIBIL password", "Car insurance"], 1, "Valuation supports how much the lender may fund."),
        ("A balance transfer means:", ["Selling the house", "Moving the outstanding home loan to another lender", "Adding a tenant", "Closing insurance"], 1, "The outstanding loan moves. The house is not sold."),
        ("A top-up is:", ["A new house purchase", "Extra funds on an existing home loan, subject to lender rules", "A credit card", "A tax refund"], 1, "Top-up sits on an existing home loan relationship."),
        ("In an under-construction case, disbursal is usually:", ["Always in one shot on day one", "Linked to construction stages set by the lender", "Paid to the DSA", "Not related to the builder"], 1, "Stage-wise disbursal follows construction progress."),
        ("An earning co-applicant is added mainly to:", ["Change the city", "Support repayment capacity, if the lender accepts", "Skip KYC", "Avoid valuation"], 1, "Combined income can support eligibility. The lender decides."),
        ("You should not tell a home loan customer:", ["Documents will be checked", "Approval and rate are guaranteed today", "Legal check is part of the process", "The lender will confirm the amount"], 1, "Approval and rate stay with the lender."),
        ("Property papers in a home loan file typically include:", ["Only a selfie", "Sale agreement or title papers, plus KYC and income proof", "A restaurant menu", "A credit card PIN"], 1, "The lender needs property papers with identity and income."),
        ("If the customer wants both a new home loan and a top-up, you should:", ["Mix them into one unclear note", "Record each requirement separately for the partner", "Promise both", "Skip the property city"], 1, "Clear requirements prevent a wrong product login."),
    ]),
    "auto-loan-pro": _quiz("Auto Loan Pro", "Auto Certified", 220, [
        ("An auto loan enquiry should first confirm:", ["Favourite music", "New or used vehicle, and the city", "Shoe size", "Social media handle"], 1, "New and used vehicle files need different papers."),
        ("A quotation is usually needed when:", ["The vehicle is not yet purchased", "The customer wants a credit card", "The loan is a home loan", "KYC is already rejected"], 0, "A new vehicle file starts from the dealer quotation."),
        ("For a used vehicle, the lender usually also looks at:", ["Only the colour", "RC and vehicle age, along with income papers", "School marksheet only", "Export invoice"], 1, "Used-vehicle funding depends on the vehicle record and age rules of the lender."),
        ("Auto loan approval is decided by:", ["The DSA on the first call", "The lender after assessing the file", "The customer", "The website form"], 1, "Do not promise approval on the call."),
        ("Hypothecation on a vehicle loan means:", ["The vehicle is gifted", "The lender's charge is marked on the vehicle until the loan is closed", "Insurance is cancelled", "RC is destroyed"], 1, "The RC carries the lender charge during the loan."),
        ("Income proof is still required because:", ["The vehicle is collateral, but repayment still depends on income", "KYC is optional", "Used cars need no papers", "The dealer pays the EMI"], 0, "Security does not replace repayment capacity."),
        ("If the customer has not chosen a vehicle yet, you should:", ["Invent a quotation", "Record the requirement and wait for the quotation", "Promise disbursal today", "Skip the city"], 1, "A made-up quotation creates a false file."),
        ("Vehicle insurance in an auto loan is:", ["Never discussed", "Usually required by the lender as part of the vehicle file", "A substitute for KYC", "Paid as DSA commission"], 1, "Lenders typically want the financed vehicle insured."),
        ("A DSA should not:", ["Collect KYC", "Promise a rate or same-day sanction", "Note new or used", "Fix a callback"], 1, "Rate and sanction stay with the lender."),
        ("The right next step after a complete auto enquiry is:", ["Tell the customer the loan is sanctioned", "Pass the file to the partner for documents", "Ask for a success fee", "Delete the lead"], 1, "Documents and lender login come after a clean requirement."),
    ]),
    "used-car-loan-guide": _quiz("Used Car Loan Guide", "Used Car Certified", 220, [
        ("A used car loan file should first confirm:", ["Favourite colour", "RC availability, vehicle age, and the city", "School marks", "A credit card PIN"], 1, "Used-vehicle funding depends on the vehicle record and lender age rules."),
        ("The lender usually checks on a used vehicle:", ["Only the stereo", "RC, insurance, and income papers", "A holiday photo", "The DSA badge"], 1, "The vehicle record and repayment papers both matter."),
        ("You should not promise:", ["A document list", "A rate, LTV, or same-day sanction", "A callback", "That RC will be reviewed"], 1, "Rate and sanction stay with the lender."),
        ("If RC is not in the customer's name, you should:", ["Ignore it", "Stop and tell the partner", "Change the RC yourself", "Skip KYC"], 1, "Ownership mismatch is a file risk."),
        ("Income proof is required because:", ["The car is enough", "Repayment still depends on income", "KYC is optional", "The dealer pays the EMI"], 1, "Security does not replace repayment capacity."),
        ("Hypothecation means:", ["The car is gifted", "The lender charge stays on the vehicle until closure", "Insurance is cancelled", "RC is destroyed"], 1, "The RC carries the lender charge during the loan."),
        ("If the customer has not chosen a vehicle, you should:", ["Invent an RC", "Record the requirement and wait", "Promise disbursal today", "Skip the city"], 1, "A made-up vehicle creates a false file."),
        ("The right next step after a complete used-car enquiry is:", ["Say the loan is sanctioned", "Pass the file to the partner for documents", "Ask for a success fee", "Delete the lead"], 1, "Documents and lender login come after a clean requirement."),
    ]),
    "education-loan-guide": _quiz("Education Loan Guide", "Education Certified", 240, [
        ("An education loan enquiry should first capture:", ["The student's favourite sport", "Course, institute, country, and city", "Only the parent's car", "A property title"], 1, "The course and place of study define the file."),
        ("A parent or guardian often joins because:", ["The form looks empty", "The student may not yet have income, so a co-applicant supports the file", "KYC is banned for students", "The lender requires a vehicle"], 1, "Many student files rely on a co-applicant. The lender decides."),
        ("Admission proof is collected:", ["Before the course is known", "When the partner prepares the lender file", "Instead of KYC", "Only after disbursal"], 1, "Admission or offer papers support the education purpose."),
        ("You should not tell a student:", ["Documents will be listed", "The loan is approved because admission is confirmed", "A co-applicant may be needed", "The lender will assess the file"], 1, "Admission is not a loan sanction."),
        ("India and abroad education files differ mainly in:", ["The need for any KYC", "Course cost, forex, and extra papers the lender asks for", "The need to know the city", "Whether a phone number is required"], 1, "Abroad files usually carry extra cost and document checks."),
        ("Moratorium, if a lender offers it, means:", ["The loan is waived", "Repayment start can be deferred as per the lender's terms", "Interest never applies", "The course is free"], 1, "Moratorium is a lender term, not a waiver. Do not invent the terms."),
        ("Collateral, if any, is decided by:", ["The telecaller", "The lender, based on amount and policy", "The student alone", "The website"], 1, "Do not promise that no security will be asked."),
        ("A complete education file usually includes:", ["Only a selfie", "KYC, course papers, and co-applicant income papers where required", "A vehicle RC only", "An export order"], 1, "Student, course, and co-applicant papers travel together."),
        ("RupeeDial should be described as:", ["The university", "A platform that routes the education loan enquiry", "The lender", "The visa office"], 1, "Do not present RupeeDial as the lender or the institute."),
        ("If the course is not yet confirmed, you should:", ["Promise sanction", "Record the tentative course and follow up", "Close the lead as disbursed", "Ask for cash"], 1, "An unconfirmed course is not ready for a firm lender login."),
    ]),
    "credit-card-closer": _quiz("Credit Card Closer", "Card Certified", 200, [
        ("Before a card application, ask:", ["Favourite app", "Income, existing cards, and city", "Shoe size", "Vehicle RC"], 1, "Income and existing cards help pick a suitable application."),
        ("Paying only the minimum due usually means:", ["No further cost", "Interest can apply on the unpaid balance", "The limit doubles", "The card closes"], 1, "Minimum due avoids a late fee miss, but unpaid balance can attract interest."),
        ("The interest-free period on purchases generally needs:", ["Only the minimum due", "Payment of the total amount due by the due date", "A cash withdrawal", "A new application"], 1, "Full payment by the due date keeps eligible purchases interest-free."),
        ("A lifetime-free card means:", ["No interest ever", "No joining or annual fee, while other charges can still apply", "No KYC", "Unlimited cash withdrawal"], 1, "LTF refers to fees, not to interest or every charge."),
        ("Card approval is decided by:", ["The DSA", "The card issuer", "The customer", "The CRM"], 1, "Never promise that a card will be issued."),
        ("A secured card is often used when:", ["The customer wants a home loan", "The customer is new to credit and the issuer asks for a deposit", "GST is missing", "The city is unknown"], 1, "A deposit-backed card can help build history. The issuer decides."),
        ("Cash withdrawal on a card is usually:", ["Free and interest-free", "Charged, and interest can start immediately", "The same as a purchase", "Required every month"], 1, "Cash advances are not treated like normal purchases."),
        ("You should not:", ["Explain the due date", "Promise approval or a credit limit", "Ask about existing cards", "Share the document list"], 1, "Limit and approval stay with the issuer."),
        ("KYC for a card still needs:", ["Only a nickname", "Identity, address, and income proof as the issuer asks", "A property mortgage", "An export invoice"], 1, "Issuers run KYC before issuing a card."),
        ("After the customer agrees to apply, the next step is:", ["Say the card is approved", "Collect the issuer's application papers through the partner", "Ask for a guarantee fee", "Close the lead as disbursed"], 1, "Application is not approval."),
    ]),
    "lap-specialist": _quiz("LAP Specialist", "LAP Certified", 350, [
        ("Loan against property is:", ["An unsecured personal loan", "A secured loan against eligible property", "A credit card", "A mutual fund"], 1, "The property is mortgaged to the lender."),
        ("Before discussing amount, check:", ["The customer's playlist", "Whether the customer owns the property and the title looks usable", "Social media", "Car colour"], 1, "No clear ownership means the file cannot move."),
        ("Residential and commercial LAP files differ because:", ["KYC is skipped for shops", "Lenders treat property type, use, and liquidity differently", "City is not needed", "Income is ignored"], 1, "Property type changes lender comfort and documents."),
        ("An encumbrance check looks for:", ["Paint quality", "Existing charges or loans on the property", "School fees", "GST rate"], 1, "Existing charges affect whether a fresh mortgage is possible."),
        ("Valuation and legal opinion are done by:", ["The customer on WhatsApp", "Professionals appointed in the lender process", "The telecaller", "The DSA alone"], 1, "Do not give a verbal valuation as if it were final."),
        ("LAP is usually considered when:", ["The customer has no property", "The customer can offer property and needs a larger or longer facility", "The need is a credit card", "KYC is refused"], 1, "Property security is the core of LAP."),
        ("You should not promise:", ["That papers will be checked", "A loan-to-value percentage or sanction amount", "That title will be reviewed", "A callback"], 1, "LTV and sanction stay with the lender."),
        ("Income still matters on LAP because:", ["Property replaces all repayment checks", "The borrower must still be able to service the EMI", "KYC is optional", "Title is irrelevant"], 1, "Security does not remove repayment assessment."),
        ("If the title is disputed, you should:", ["Push the file anyway", "Stop and tell the partner the title issue", "Hide the dispute", "Ask for a fee to clear it"], 1, "A disputed title is not a clean LAP file."),
        ("The first document conversation should cover:", ["Only PAN", "Title chain, KYC, income, and property papers", "A selfie only", "A credit card PIN"], 1, "LAP files fail most often on incomplete property papers."),
    ]),
    "health-insurance-advisor": _quiz("Health Insurance Advisor", "Health Certified", 280, [
        ("A health insurance conversation should first ask:", ["Favourite hospital brand only", "Who needs cover, city, and any existing policy", "Vehicle number", "GST turnover"], 1, "Cover depends on members, location, and what is already insured."),
        ("A family floater means:", ["Each person has a separate unused limit that never mixes", "One sum insured is shared by the covered family", "Only parents are covered", "Cover is only for accidents abroad"], 1, "Members draw from one shared sum insured."),
        ("A pre-existing disease should be:", ["Hidden to keep premium low", "Disclosed on the proposal", "Mentioned only after a claim", "Ignored if the customer asks"], 1, "Non-disclosure can put a claim at risk."),
        ("A waiting period means:", ["The policy never pays", "Some covers start only after the period stated in the policy", "Premium is refunded", "KYC is skipped"], 1, "Waiting periods are policy terms. Read them; do not invent them."),
        ("Cashless treatment generally means:", ["The customer never informs the insurer", "A network hospital can settle eligible bills with the insurer", "Every hospital is covered", "The claim is always paid in full"], 1, "Cashless depends on network, policy terms, and approval."),
        ("You should not:", ["Ask about existing cover", "Promise that a claim will be paid", "Explain that underwriting exists", "Share the proposal checklist"], 1, "Claim decisions stay with the insurer."),
        ("RupeeDial on an insurance enquiry is:", ["The insurer", "A platform that routes the requirement to the right partner", "The hospital", "The regulator"], 1, "Do not present RupeeDial as the insurance company."),
        ("A top-up or super top-up is:", ["A replacement that cancels the base policy automatically", "Extra cover that usually starts after a deductible, as the policy defines", "A life policy", "A loan"], 1, "Explain it as additional cover, subject to the policy wording."),
        ("Nominee and member details matter because:", ["They decorate the form", "The policy must name the right people", "They replace medical disclosure", "They set the DSA payout"], 1, "Wrong member details create claim trouble later."),
        ("If the customer wants a lower premium by hiding diabetes, you should:", ["Agree", "Refuse and explain that disclosure is required", "Leave the field blank", "Ask for cash"], 1, "Never help conceal a medical fact."),
    ]),
    "life-insurance-advisor": _quiz("Life Insurance Advisor", "Life Certified", 240, [
        ("Term life cover is mainly meant to:", ["Guarantee stock-market returns", "Pay a sum to the nominee if the life assured dies during the term, subject to policy terms", "Replace a home loan", "Pay hospital bills only"], 1, "Term cover is protection, not a promised investment return."),
        ("A savings-linked life plan should be explained as:", ["A fixed deposit with no conditions", "A life policy whose benefits follow the policy contract", "A credit card", "A Mudra loan"], 1, "Do not describe a life policy as a guaranteed investment unless the contract says so."),
        ("The nominee is:", ["The DSA", "The person named to receive the claim, as the policy allows", "The lender", "The hospital"], 1, "Nominee details must be accurate."),
        ("Income and occupation matter because:", ["They set the website colour", "The insurer uses them in underwriting", "They replace KYC", "They decide the city"], 1, "Underwriting stays with the insurer."),
        ("You should not:", ["Ask the protection need", "Promise claim payment or returns", "Explain that medicals may be asked", "Record the smoker or health answers honestly"], 1, "Never promise a claim or a return."),
        ("Life cover and a loan are:", ["The same product", "Different products; a loan file is not a life policy", "Both issued by RupeeDial as lender", "Both credit cards"], 1, "Do not mix a loan sanction with insurance cover."),
        ("Medical questions on a proposal should be:", ["Skipped", "Answered truthfully by the customer", "Filled by the DSA from guesswork", "Left blank"], 1, "The proposer must disclose. The advisor must not invent answers."),
        ("RupeeDial should be described as:", ["The life insurer", "A platform that routes the insurance enquiry", "IRDAI", "The nominee"], 1, "The insurer issues the policy."),
        ("A customer asking 'will I get my money back?' should hear:", ["Yes, always, with profit", "The answer depends on the policy type and its contract", "Returns are guaranteed by RupeeDial", "Premium is optional"], 1, "Only the policy contract defines benefits."),
        ("If the customer wants to hide a health condition, you should:", ["Help hide it", "Stop and insist on truthful disclosure", "Change the date of birth", "Collect a fee"], 1, "False proposals put the claim at risk."),
    ]),
    "motor-insurance-advisor": _quiz("Motor Insurance Advisor", "Motor Certified", 200, [
        ("A motor insurance enquiry should first confirm:", ["Favourite colour only", "Vehicle type, registration, and whether it is a renewal", "Home loan amount", "GST of the employer"], 1, "Vehicle identity and renewal status define the quote request."),
        ("Third-party cover mainly addresses:", ["The owner's own car repair only", "Legal liability to others, as the policy and law require", "Health claims", "Life cover"], 1, "Third-party cover is about liability to others."),
        ("Own-damage cover mainly addresses:", ["Injury to a third person only", "Damage to the insured vehicle, subject to policy terms", "Home burglary", "Loan EMI"], 1, "Own damage is about the insured vehicle."),
        ("A renewal conversation should check:", ["Only the premium rumour", "Expiry date, claims in the last policy, and vehicle details", "The customer's CIBIL only", "A property title"], 1, "Expiry and claim history affect the renewal file."),
        ("You should not:", ["Ask for the RC copy at the document step", "Promise that a claim will be paid", "Confirm the vehicle number", "Note the expiry date"], 1, "Claim settlement stays with the insurer."),
        ("IDV, where the insurer uses it, is:", ["The DSA commission", "The insurer's declared value basis for the vehicle, as per policy rules", "The customer's salary", "A loan amount"], 1, "Do not invent an IDV. The insurer sets it."),
        ("RupeeDial on a motor enquiry is:", ["The insurer", "A platform that routes the requirement", "The RTO", "The surveyor"], 1, "The insurer issues the policy."),
        ("If the vehicle is used for commercial hire, you should:", ["Hide that fact", "Record the usage correctly for the insurer", "Treat it as a private car", "Skip KYC"], 1, "Wrong usage can affect cover."),
        ("A claim conversation should:", ["Promise payment", "Tell the customer to inform the insurer and follow the claim process", "Ask the customer to repair first and hide the accident", "Delete photos"], 1, "Do not coach a false claim story."),
        ("After requirement capture, the next step is:", ["Say the policy is issued", "Pass RC, previous policy, and KYC to the partner", "Ask for a cash discount from the customer", "Close the lead as paid"], 1, "A quote request is not a policy."),
    ]),
    "msme-loan-advisor": _quiz("MSME Loan Advisor", "MSME Certified", 280, [
        ("An MSME loan enquiry should first capture:", ["The owner's hobby", "Business type, city, and how long the unit has run", "Only the personal CIBIL", "A vehicle colour"], 1, "Business identity and vintage come before product talk."),
        ("GST returns, where the business has them, help show:", ["Property title", "Reported turnover", "Vehicle insurance", "School fees"], 1, "GST is one view of business activity. Not every unit is registered."),
        ("Bank statements help the lender see:", ["Social media reach", "Credits, balances, and bounce history", "The DSA target", "Paint quality"], 1, "Banking shows how the business actually moves money."),
        ("Udyam registration is:", ["A personal PAN", "The MSME registration that many lenders ask for", "A credit card", "A home loan sanction"], 1, "Ask whether Udyam exists. Do not invent a registration."),
        ("You should not:", ["Ask for ITR if available", "Promise sanction or a limit", "Note GST status", "Record the city"], 1, "The lender decides the facility."),
        ("A new unit with no vintage is:", ["Automatically a large MSME loan", "A different conversation from a running business with statements", "Always rejected by rule", "A credit card"], 1, "Vintage changes which product and papers fit."),
        ("Business KYC usually includes:", ["Only a selfie", "PAN, business proof, KYC of owners, and banking papers", "A school ID only", "A nominee form only"], 1, "Owner and business papers travel together."),
        ("If the customer wants money for a machine and also for stock, you should:", ["Force both into one vague note", "Record each need so the partner can pick the product", "Promise both", "Skip the business type"], 1, "Asset purchase and working capital are different needs."),
        ("RupeeDial on an MSME enquiry is:", ["The bank", "A platform that routes the business requirement", "The GST portal", "The guarantor"], 1, "Do not present RupeeDial as the lender."),
        ("Repeated cheque bounces in statements are:", ["A positive sign", "A repayment warning the lender will see", "Ignored", "A reason to promise a higher limit"], 1, "Do not hide bounces. The statements will show them."),
    ]),
    "mudra-loan-guide": _quiz("Mudra Loan Guide", "Mudra Certified", 220, [
        ("A Mudra enquiry is mainly for:", ["A salaried personal vacation", "A micro or small business funding need", "A credit card upgrade", "A mutual fund SIP"], 1, "Mudra is a business route for small units, not a personal loan."),
        ("The first call should confirm:", ["The category you want to promise", "Business activity, city, and whether the unit is new or running", "The customer's car", "A property LTV"], 1, "Category and sanction stay with the lender."),
        ("You should not tell the customer:", ["Documents will be listed", "Shishu, Kishore, or Tarun is already approved", "The partner will check the file", "KYC is required"], 1, "Never promise a Mudra category."),
        ("Mudra is not:", ["A business funding conversation", "A substitute for a home loan or LAP", "Something a lender assesses", "Linked to a business activity"], 1, "Do not park a property loan as Mudra."),
        ("Useful papers often include:", ["Only a selfie", "KYC, business proof, and bank statements where available", "A sale deed only", "A vehicle RC only"], 1, "The lender asks for identity and business evidence."),
        ("If the business is not yet started, you should:", ["Promise disbursal", "Record that it is a new unit and let the partner assess fit", "Mark it disbursed", "Skip the city"], 1, "A new unit is not the same file as a running shop."),
        ("RupeeDial should be described as:", ["The Mudra lender", "A platform that routes the enquiry", "The government department that sanctions", "The guarantor"], 1, "RupeeDial does not sanction Mudra loans."),
        ("A customer asking for a personal medical loan should be:", ["Forced into Mudra", "Kept on the product that matches the need", "Promised Mudra approval", "Asked to invent a business"], 1, "Do not invent a business to fit a scheme."),
        ("Collateral questions should be answered as:", ["Never asked, guaranteed", "Decided by the lender and the applicable scheme rules", "Always required by RupeeDial", "Waived if a fee is paid"], 1, "Do not promise that no security will be asked."),
        ("After a clean Mudra requirement, the next step is:", ["Say the loan is sanctioned", "Hand KYC and business papers to the partner", "Collect a success fee", "Delete the lead"], 1, "Requirement capture is not sanction."),
    ]),
    "machinery-loan-guide": _quiz("Machinery Loan Guide", "Machinery Certified", 240, [
        ("A machinery loan enquiry should first ask:", ["The machine colour only", "What machine, new or used, and the business city", "The owner's school", "A credit card PIN"], 1, "The asset and the business location define the file."),
        ("A quotation matters because:", ["It replaces KYC", "It shows what asset is being funded and at what supplier price", "It is a sanction letter", "It is optional decoration"], 1, "The lender funds against a real asset quote, not a guess."),
        ("Used machinery usually needs:", ["No papers", "Extra checks on age, condition, and ownership papers", "Only a selfie", "A home loan title"], 1, "Used assets carry extra lender checks."),
        ("Machinery funding is usually structured as:", ["A credit card cash withdrawal", "A term facility matched to the asset, if the lender agrees", "A health policy", "A SIP"], 1, "Do not park a machine purchase on a card or OD by default."),
        ("You should not promise:", ["That the quotation will be reviewed", "Disbursal date or sanction", "That KYC will be collected", "A callback"], 1, "Timing and sanction stay with the lender."),
        ("The business still needs to show:", ["Only the machine photo", "That it can repay, through income or banking evidence", "A nominee only", "A school certificate"], 1, "The asset does not replace repayment capacity."),
        ("If the supplier is not chosen, you should:", ["Invent a quotation", "Record the machine need and wait for the quote", "Mark the lead disbursed", "Skip the city"], 1, "A fake quotation is a false file."),
        ("Margin money, if the lender asks for it, is:", ["A DSA fee", "The borrower's own contribution, as the lender sets", "A subsidy guaranteed by RupeeDial", "Optional decoration"], 1, "Do not invent the margin. The lender states it."),
        ("RupeeDial on this enquiry is:", ["The machine supplier", "A platform that routes the requirement", "The lender", "The valuer"], 1, "Keep the platform role clear."),
        ("After the requirement is clear, pass:", ["A verbal promise", "Quotation, KYC, and business papers to the partner", "Only the customer's nickname", "A blank form"], 1, "The partner needs the asset and business papers."),
    ]),
    "working-capital-guide": _quiz("Working Capital Guide", "WC Certified", 240, [
        ("Working capital is mainly for:", ["Buying a house to live in", "Day-to-day business needs such as stock and receivables gaps", "A life insurance claim", "A credit card reward"], 1, "It funds the operating cycle, not a personal asset purchase."),
        ("A working capital call should confirm:", ["The owner's hobby", "Business type, city, and why cash is tight", "Only the personal loan amount", "Vehicle colour"], 1, "The reason for the gap decides the product."),
        ("Stock and receivables statements help show:", ["Property title", "What the business holds and what customers owe", "CIBIL password", "School fees"], 1, "Lenders look at the operating cycle."),
        ("Working capital is different from a machinery loan because:", ["KYC is not needed", "One funds operations and the other funds a long-life asset", "City is optional", "Banking is ignored"], 1, "Do not mix the two needs in one unclear file."),
        ("You should not promise:", ["That statements will be reviewed", "A limit or interest rate", "A document list", "A callback"], 1, "Limit and pricing stay with the lender."),
        ("GST and bank statements, where available, help:", ["Replace the business name", "Show turnover and cash movement", "Skip KYC", "Guarantee approval"], 1, "They support assessment. They do not guarantee a limit."),
        ("A seasonal business should be asked:", ["To hide the season", "When sales peak and when cash is short", "To apply for a home loan instead", "To skip banking"], 1, "Seasonality explains the working-capital need."),
        ("If the customer actually wants to buy a machine, you should:", ["Force it into working capital", "Record the asset need separately", "Promise an OD", "Skip the quotation"], 1, "Wrong product choice wastes the file."),
        ("RupeeDial on this enquiry is:", ["The lender", "A platform that routes the business requirement", "The auditor", "The supplier"], 1, "Do not present RupeeDial as the bank."),
        ("The next step after a clear requirement is:", ["Say the limit is sanctioned", "Collect banking and business papers through the partner", "Ask for a customer fee", "Close as disbursed"], 1, "Papers come before any lender decision."),
    ]),
    "business-loan-mastery": _quiz("Business Loan Mastery", "BL Certified", 300, [
        ("A business loan conversation should start with:", ["A promised rate", "Business type, vintage, city, and the use of funds", "The DSA's monthly target", "A property LTV"], 1, "Use of funds decides whether the product fits."),
        ("ITR and financials, where available, help show:", ["Vehicle colour", "Declared business income", "School marks", "Insurance nominee"], 1, "Income evidence supports the file."),
        ("An unsecured business loan means:", ["A house is always mortgaged", "The lender relies more on business cash flow and credit, without that property mortgage", "No documents are needed", "Approval is automatic"], 1, "Unsecured does not mean paperless or guaranteed."),
        ("You should not:", ["Ask how long the business has run", "Promise approval because GST exists", "Note the city", "Collect bank statements"], 1, "GST registration is not a sanction."),
        ("Banking analysis looks at:", ["Instagram likes", "Turnover credits, average balance, and bounces", "The office paint", "The DSA badge"], 1, "Statements show repayment behaviour."),
        ("If the need is only a short cash gap, consider whether:", ["A home loan is the only option", "Working capital, CC, or OD may fit better than a term business loan", "A credit card must be issued", "KYC can be skipped"], 1, "Match the product to the cash cycle."),
        ("Owner KYC is required because:", ["The form looks empty", "The lender must identify the people behind the business", "It replaces financials", "It sets the interest rate"], 1, "Business files still need personal KYC of owners."),
        ("RupeeDial should be described as:", ["An NBFC that sanctions", "A platform that routes the business loan enquiry", "The GST department", "The auditor"], 1, "Do not call RupeeDial a bank or NBFC."),
        ("A customer offering cash to 'speed up' sanction should be told:", ["Yes, if the amount is small", "No. Approval cannot be bought", "Pay the DSA directly", "Pay after disbursal only"], 1, "Never take a fee from the customer for sanction."),
        ("A complete business file is ready to move when:", ["The customer says yes on the phone", "Requirement, KYC, and available financial papers are with the partner", "A rate is promised", "The lead is marked disbursed"], 1, "Interest is not a complete file."),
    ]),
    "startup-business-loan": _quiz("Startup Business Loan", "Startup Certified", 220, [
        ("A startup enquiry should first ask:", ["The founder's favourite app", "Whether the unit has started, and for how long", "A property LTV", "A vehicle RC"], 1, "Idea stage and running stage are different files."),
        ("You should not promise:", ["A document list", "Funding or investor-style approval", "That KYC will be collected", "A callback"], 1, "Do not speak like a guaranteed funder."),
        ("A simple project note helps show:", ["The founder's playlist", "What the business will do and what the money is for", "The DSA commission", "A CIBIL password"], 1, "The lender or scheme partner needs a clear use of funds."),
        ("Founder KYC is needed because:", ["Startups skip identity checks", "The people behind the unit must be identified", "It replaces the project note", "It guarantees sanction"], 1, "New units still need KYC."),
        ("If the business has no bank history yet, you should:", ["Invent statements", "Record that vintage is short and let the partner assess", "Mark it disbursed", "Promise a limit"], 1, "Missing history is a fact, not something to fabricate."),
        ("Startup funding talk must not:", ["Ask the city", "Present RupeeDial as the investor or lender", "Ask the activity", "Collect KYC"], 1, "RupeeDial routes the enquiry. It does not fund the startup."),
        ("A running business of several years is:", ["Always a startup file", "Usually a different MSME or business loan conversation", "Ineligible for any product", "A credit card only"], 1, "Do not label every business a startup."),
        ("Useful early papers include:", ["Only a logo", "KYC, a project outline, and any registration the unit already has", "A sale deed only", "A hospital bill"], 1, "Collect what exists. Do not invent registrations."),
        ("If the founder wants a personal loan for household use, you should:", ["Force a startup loan", "Keep the enquiry on the matching personal product", "Promise startup approval", "Ask them to invent a company"], 1, "Product must match the real need."),
        ("The next step after a clear startup requirement is:", ["Announce sanction", "Pass the note and KYC to the partner", "Collect a success fee", "Delete the lead"], 1, "Partner review comes before any lender or scheme step."),
    ]),
    "cgtmse-loan-guide": _quiz("CGTMSE Loan Guide", "CGTMSE Certified", 240, [
        ("CGTMSE is best described as:", ["A cash subsidy paid to the DSA", "A credit guarantee cover that can support eligible MSE loans", "A personal loan", "A mutual fund"], 1, "It is a guarantee arrangement, not cash in the customer's hand."),
        ("You should not promise:", ["That the partner will check eligibility", "Collateral-free approval", "That KYC is needed", "A callback"], 1, "Guarantee cover does not mean the lender must approve."),
        ("The unit generally needs to be:", ["A salaried individual with no business", "A micro or small enterprise, as the scheme and lender define", "A listed company only", "A credit card holder only"], 1, "Do not push an ineligible profile as CGTMSE."),
        ("Collateral questions should be answered as:", ["Never taken, guaranteed", "Decided by the lender under the applicable cover rules", "Always waived by RupeeDial", "Waived for a fee"], 1, "Do not promise zero collateral."),
        ("Useful papers still include:", ["Only a selfie", "Business KYC, Udyam or equivalent proof if available, and financial papers", "A vehicle RC only", "A nominee form only"], 1, "Guarantee cover does not remove the loan file."),
        ("RupeeDial on a CGTMSE enquiry is:", ["The guarantee trust", "A platform that routes the MSME requirement", "The lender", "The auditor"], 1, "Keep the platform role accurate."),
        ("A customer asking 'is approval guaranteed because of CGTMSE?' should hear:", ["Yes", "No. The lender still appraises the file", "Yes, if GST exists", "Yes, after a fee"], 1, "Appraisal stays with the lender."),
        ("If the business is medium-scale and may not fit, you should:", ["Force the CGTMSE label", "Record the facts and let the partner check scheme fit", "Promise cover", "Hide the turnover"], 1, "Scheme fit is checked, not assumed."),
        ("Guarantee cover is not:", ["A reason to skip documents", "A cash grant that replaces the loan", "Something the lender process may use", "Relevant to eligible MSE credit"], 1, "The customer still has a loan obligation if sanctioned."),
        ("The next step after requirement capture is:", ["Say the guarantee is issued", "Pass business papers to the partner for lender login", "Collect a fee", "Mark disbursed"], 1, "Cover and sanction are not decided on the first call."),
    ]),
    "pmegp-loan-guide": _quiz("PMEGP Loan Guide", "PMEGP Certified", 240, [
        ("PMEGP conversations are mainly about:", ["A salaried personal loan", "A new micro-enterprise project, subject to scheme rules", "A credit card", "A home loan top-up"], 1, "PMEGP is tied to eligible new units, not every business need."),
        ("You should not promise:", ["That a project note will be prepared", "Subsidy amount or approval", "That KYC is required", "A callback"], 1, "Subsidy and sanction are not decided by the DSA."),
        ("A key first check is:", ["The founder's playlist", "Whether the unit is genuinely new", "The car model", "The CIBIL password"], 1, "An existing unit dressed up as new is the wrong file."),
        ("A project outline should cover:", ["Only the logo", "Activity, location, and a basic cost idea", "The DSA target", "A property LTV"], 1, "The partner needs a real project picture."),
        ("RupeeDial on a PMEGP enquiry is:", ["The sanctioning agency", "A platform that routes the enquiry", "The bank", "The subsidy payer"], 1, "Do not present RupeeDial as the scheme authority."),
        ("If the customer already runs the same unit, you should:", ["Still file it as a new PMEGP unit", "Record the existing business and let the partner check fit", "Promise subsidy", "Hide the vintage"], 1, "Facts first. Scheme fit later."),
        ("Subsidy, if the scheme allows it, is:", ["Paid by the DSA", "Handled under scheme and lender process, not promised on the call", "Guaranteed by RupeeDial", "A customer fee"], 1, "Never quote a subsidy figure as certain."),
        ("KYC and project papers are:", ["Optional", "Required before any serious scheme or lender step", "Replaced by a verbal promise", "Needed only after disbursal"], 1, "No papers, no file."),
        ("A personal wedding loan should be:", ["Filed as PMEGP", "Kept on the matching personal product", "Promised as subsidy", "Hidden as a new factory"], 1, "Do not misuse a scheme label."),
        ("The next step is:", ["Announce approval", "Pass KYC and the project outline to the partner", "Collect a fee for subsidy", "Mark disbursed"], 1, "The partner and the official process decide the next formal step."),
    ]),
    "standup-india-guide": _quiz("Stand-Up India Guide", "Stand-Up Certified", 220, [
        ("Stand-Up India talk should start by asking:", ["The founder's favourite bank logo", "Whether the enterprise is greenfield, and the activity", "A home loan amount", "A credit card PIN"], 1, "Greenfield status is central. Do not assume it."),
        ("You should not:", ["Collect KYC", "Assume category eligibility on the call", "Ask the city", "Note the activity"], 1, "Eligibility is checked against scheme rules, not guessed."),
        ("A greenfield unit means:", ["An old unit with a new name only", "A new enterprise in the eligible activity, as the scheme defines", "A personal loan", "A credit card"], 1, "Do not relabel an existing unit without checking."),
        ("RupeeDial on this enquiry is:", ["The sanctioning bank", "A platform that routes the requirement", "The scheme portal", "The guarantor"], 1, "Keep the role accurate."),
        ("You should not promise:", ["A document list", "Approval or a loan amount", "That the partner will review", "A callback"], 1, "Amount and approval stay with the lender."),
        ("Useful papers include:", ["Only a selfie", "KYC, activity details, and a project outline", "A vehicle RC only", "A hospital bill"], 1, "The file needs identity and a real project."),
        ("If eligibility is unclear, you should:", ["Promise the scheme anyway", "Record the facts and let the partner check", "Ask the customer to change category on paper", "Skip KYC"], 1, "Never coach a false eligibility claim."),
        ("An existing business seeking expansion is:", ["Automatically Stand-Up India", "Possibly a different MSME product, after the partner checks", "Always rejected", "A mutual fund"], 1, "Do not force every MSME file into this scheme."),
        ("The customer should hear that:", ["RupeeDial sanctions the loan", "The lender and scheme process decide", "Approval is guaranteed", "No documents are needed"], 1, "Set the decision-maker correctly."),
        ("The next step is:", ["Say the loan is sanctioned", "Pass KYC and the project note to the partner", "Collect a fee", "Mark disbursed"], 1, "Routing is not sanction."),
    ]),
    "subsidy-msme-guide": _quiz("Subsidy Linked MSME", "Subsidy Certified", 220, [
        ("A subsidy-linked MSME file should separate:", ["City and phone", "Loan appraisal and any later subsidy release", "KYC and PAN", "Name and business"], 1, "Subsidy is not the same event as loan sanction."),
        ("You should not promise:", ["That papers will be checked", "A subsidy amount or release date", "A callback", "That the activity will be recorded"], 1, "Do not quote a subsidy as certain."),
        ("The first facts to capture are:", ["The owner's hobby", "Activity, city, and whether the unit is new or existing", "Only personal CIBIL", "Vehicle colour"], 1, "Scheme fit depends on the real activity and unit status."),
        ("Project cost details matter because:", ["They set the DSA badge", "Any scheme check looks at what the project actually costs", "They replace KYC", "They guarantee subsidy"], 1, "Collect a realistic cost picture. Do not invent it."),
        ("RupeeDial on this enquiry is:", ["The subsidy authority", "A platform that routes the MSME requirement", "The lender", "The auditor"], 1, "Do not present RupeeDial as the scheme office."),
        ("If the customer wants cash without a project, you should:", ["Promise subsidy", "Stop and clarify the real need", "Invent a project cost", "Mark disbursed"], 1, "No project, no subsidy-linked file."),
        ("Lender appraisal still matters because:", ["Subsidy replaces the loan check", "A subsidy-linked case still needs a fundable project and borrower", "KYC is skipped", "Banking is irrelevant"], 1, "Subsidy talk does not remove credit appraisal."),
        ("Documents usually include:", ["Only a selfie", "KYC, activity proof, and project papers", "A credit card PIN", "A nominee form only"], 1, "The partner needs a complete project file."),
        ("A customer asking for a guaranteed subsidy should hear:", ["Yes", "No. Scheme rules and the official process decide", "Yes, if GST exists", "Yes, after a fee"], 1, "Never guarantee subsidy."),
        ("The next step is:", ["Announce subsidy credit", "Pass the project file to the partner", "Collect a fee", "Mark disbursed"], 1, "Routing comes before any official decision."),
    ]),
    "export-finance-guide": _quiz("Export Finance Guide", "Export Certified", 260, [
        ("An export finance call should first ask:", ["The owner's hobby", "What is exported, to which country, and the city", "A home loan amount", "A credit card PIN"], 1, "Goods and destination define the trade file."),
        ("Pre-shipment finance is mainly about:", ["Buying a house", "Funding the export before shipment, if the lender agrees", "A health claim", "A SIP"], 1, "It supports the export cycle before goods leave."),
        ("Post-shipment finance is mainly about:", ["A personal loan", "Funding after shipment, against export documents, if the lender agrees", "A car loan", "A credit card"], 1, "It sits after shipment, on the receivable side."),
        ("You should not promise:", ["That order papers will be reviewed", "A limit or rate", "A callback", "That KYC is needed"], 1, "Limit and pricing stay with the lender."),
        ("Useful papers include:", ["Only a selfie", "KYC, IEC or business proof if available, and order or invoice papers", "A school ID only", "A nominee form only"], 1, "Trade files need business and order evidence."),
        ("RupeeDial on an export enquiry is:", ["The export bank", "A platform that routes the requirement", "Customs", "The overseas buyer"], 1, "Do not present RupeeDial as the lender."),
        ("If there is no order or buyer yet, you should:", ["Invent an invoice", "Record the tentative export plan and follow up", "Promise a limit", "Mark disbursed"], 1, "A fake order is a false file."),
        ("Country and goods matter because:", ["They decorate the CRM", "Lender and compliance checks depend on what is shipped and where", "They replace KYC", "They set the DSA badge"], 1, "Trade compliance starts with accurate goods and destination."),
        ("Export finance is not:", ["A trade facility conversation", "A substitute for a personal loan", "Something a lender assesses", "Linked to shipment documents"], 1, "Keep personal needs on personal products."),
        ("The next step is:", ["Say the limit is sanctioned", "Pass order papers and KYC to the partner", "Collect a fee", "Close as disbursed"], 1, "Lender login comes after a real trade file."),
    ]),
    "import-finance-guide": _quiz("Import Finance Guide", "Import Certified", 260, [
        ("An import finance call should first ask:", ["The owner's hobby", "What goods are imported, from where, and the city", "A home loan amount", "A credit card PIN"], 1, "Goods and supplier country define the file."),
        ("Supplier invoice or proforma helps show:", ["Property title", "What is being imported and at what stated cost", "CIBIL password", "School fees"], 1, "The lender needs a real import document, not a guess."),
        ("You should not promise:", ["That supplier papers will be checked", "Bank approval or a limit", "A callback", "That KYC is needed"], 1, "The bank decides."),
        ("GST and business KYC matter because:", ["They decorate the form", "The importer must be an identifiable business", "They replace the invoice", "They guarantee the limit"], 1, "Import finance is a business facility."),
        ("RupeeDial on an import enquiry is:", ["The import bank", "A platform that routes the requirement", "Customs", "The overseas supplier"], 1, "Keep the platform role clear."),
        ("If the supplier is not final, you should:", ["Invent an invoice", "Record the goods and wait for supplier papers", "Promise disbursal", "Skip the city"], 1, "Do not fabricate trade documents."),
        ("Import finance is different from a machinery loan because:", ["KYC is skipped", "One funds a trade purchase cycle and the other may fund a fixed asset", "City is optional", "Banking is ignored"], 1, "Match the product to the actual purchase."),
        ("Useful papers include:", ["Only a selfie", "KYC, business proof, and supplier documents", "A nominee form only", "A hospital bill"], 1, "Trade papers and business KYC go together."),
        ("A customer asking for a guaranteed customs clearance should hear:", ["Yes", "No. Clearance and bank decisions are separate official steps", "Yes, after a fee", "Yes, if GST exists"], 1, "Do not promise customs or bank outcomes."),
        ("The next step is:", ["Say the limit is sanctioned", "Pass supplier papers and KYC to the partner", "Collect a fee", "Mark disbursed"], 1, "The partner prepares the lender file."),
    ]),
    "lc-bg-guide": _quiz("LC / BG Guide", "LC BG Certified", 260, [
        ("LC means:", ["A personal loan", "A letter of credit used in trade, issued by a bank if it agrees", "A credit card", "A mutual fund"], 1, "An LC is a bank trade instrument, not a cash loan by itself."),
        ("BG means:", ["A business GST return", "A bank guarantee, issued only if the bank agrees", "A home loan", "A SIP"], 1, "A BG is a bank undertaking, not a promise by the DSA."),
        ("The first question should be:", ["Favourite colour", "Whether the customer needs an LC or a BG, and who the counterparty is", "Vehicle colour", "School name"], 1, "LC and BG solve different trade needs."),
        ("You should not promise:", ["That the contract will be reviewed", "That the bank will issue the LC or BG", "A callback", "That KYC is needed"], 1, "Issuance stays with the bank."),
        ("Useful papers include:", ["Only a selfie", "KYC, business proof, and the contract or trade requirement", "A hospital bill", "A nominee form only"], 1, "The bank needs the underlying trade context."),
        ("RupeeDial on this enquiry is:", ["The issuing bank", "A platform that routes the requirement", "The beneficiary", "Customs"], 1, "Do not present RupeeDial as the issuing bank."),
        ("Margin or security, if the bank asks, is:", ["A DSA fee", "Decided by the bank", "Always zero", "Paid to the customer"], 1, "Do not promise that no margin will be asked."),
        ("If the counterparty is unknown, you should:", ["Invent a buyer name", "Record that the contract is not ready", "Promise issuance", "Mark disbursed"], 1, "A bank instrument needs a real counterparty."),
        ("LC / BG is not:", ["A trade support request", "A personal cash loan", "Something a bank assesses", "Linked to a contract"], 1, "Do not treat it as cash in hand."),
        ("The next step is:", ["Say the LC is issued", "Pass contract details and KYC to the partner", "Collect a fee", "Mark disbursed"], 1, "The bank process starts after a complete request."),
    ]),
    "invoice-finance-guide": _quiz("Invoice Financing Guide", "Invoice Certified", 240, [
        ("Invoice financing is mainly:", ["A home loan", "Funding against unpaid business invoices, if the financier agrees", "A life policy", "A credit card reward"], 1, "The invoice and the buyer sit at the centre of the file."),
        ("The first call should confirm:", ["The owner's hobby", "That invoices exist, and who the buyer is", "A property LTV", "Vehicle colour"], 1, "No invoice means this product does not fit yet."),
        ("You should not promise:", ["That invoices will be checked", "A discount rate or approval", "A callback", "That KYC is needed"], 1, "Pricing and approval stay with the financier."),
        ("A business buyer matters because:", ["It decorates the CRM", "The financier assesses who owes the invoice", "It replaces KYC", "It sets the DSA badge"], 1, "Buyer quality affects whether the invoice can be funded."),
        ("Invoice finance is different from a term business loan because:", ["KYC is skipped", "It is usually tied to specific receivables, not a long asset purchase", "City is optional", "Banking is ignored"], 1, "Do not use it for a machine or property purchase by default."),
        ("Useful papers include:", ["Only a selfie", "KYC, business proof, and the invoices", "A school ID only", "A nominee form only"], 1, "The financier needs the invoice and the business identity."),
        ("RupeeDial on this enquiry is:", ["The financier", "A platform that routes the requirement", "The buyer", "The auditor"], 1, "Do not present RupeeDial as the financier."),
        ("If invoices are not yet raised, you should:", ["Invent invoice numbers", "Record the expected billing and follow up", "Promise funding", "Mark disbursed"], 1, "Fake invoices are never acceptable."),
        ("Disputed or already-paid invoices should be:", ["Funded anyway", "Kept out and flagged to the partner", "Edited", "Hidden"], 1, "Only genuine unpaid invoices belong in the file."),
        ("The next step is:", ["Say funding is approved", "Pass invoices and KYC to the partner", "Collect a fee", "Mark disbursed"], 1, "Approval comes after financier review."),
    ]),
    "cash-credit-guide": _quiz("Cash Credit Guide", "CC Certified", 240, [
        ("Cash credit is mainly:", ["A home loan", "A working-capital limit, often against stock and receivables", "A life policy", "A credit card"], 1, "CC supports the operating cycle."),
        ("Interest on a cash credit is generally charged on:", ["The unused sanctioned amount only", "The amount actually used, as the lender's terms state", "The DSA commission", "The property tax"], 1, "Do not invent the rate. Explain the usual used-amount principle carefully."),
        ("The first call should confirm:", ["The owner's hobby", "Business type, city, and why a revolving limit is needed", "A vehicle RC", "A school name"], 1, "The need and the business identity come first."),
        ("You should not promise:", ["That stock statements will be reviewed", "A limit or rate", "A callback", "That KYC is needed"], 1, "The lender sets the limit."),
        ("Stock statements matter because:", ["They replace KYC", "They support the drawing power the lender may assess", "They guarantee approval", "They set the city"], 1, "Drawing power is a lender calculation. Do not quote it as final."),
        ("Useful papers include:", ["Only a selfie", "KYC, business proof, banking, and stock or receivable details", "A nominee form only", "A hospital bill"], 1, "CC files need operating evidence."),
        ("RupeeDial on a CC enquiry is:", ["The bank", "A platform that routes the requirement", "The auditor", "The supplier"], 1, "Do not present RupeeDial as the bank."),
        ("CC is a poor fit when the customer wants:", ["Help with stock purchase", "A long-term house purchase for self use", "A receivables gap covered", "A seasonal inventory build"], 1, "A home purchase is not a cash credit need."),
        ("If there is no current account or business banking, you should:", ["Invent statements", "Record that banking is not ready", "Promise a limit", "Mark disbursed"], 1, "Missing banking is a fact to record."),
        ("The next step is:", ["Say the limit is sanctioned", "Pass banking and stock papers to the partner", "Collect a fee", "Mark disbursed"], 1, "Sanction comes after lender assessment."),
    ]),
    "overdraft-guide": _quiz("Overdraft Guide", "OD Certified", 220, [
        ("An overdraft is mainly:", ["A home loan", "A facility to draw up to an agreed limit, if the lender sanctions it", "A life policy", "A mutual fund"], 1, "OD is a limit, not a one-time term disbursal by default."),
        ("The first call should confirm:", ["The owner's hobby", "Business or account context, city, and the cash gap", "Vehicle colour", "School name"], 1, "Know why the customer wants to overdraw."),
        ("You should not promise:", ["That statements will be reviewed", "A limit or rate", "A callback", "That KYC is needed"], 1, "The lender sets the OD."),
        ("OD differs from a term loan because:", ["KYC is skipped", "The customer can usually draw and repay within the limit, as the facility allows", "City is optional", "Banking is ignored"], 1, "Explain the revolving nature without inventing terms."),
        ("Useful papers include:", ["Only a selfie", "KYC, account or business proof, and bank statements", "A nominee form only", "A hospital bill"], 1, "The lender needs identity and banking."),
        ("RupeeDial on an OD enquiry is:", ["The bank", "A platform that routes the requirement", "The auditor", "The supplier"], 1, "Keep the role accurate."),
        ("If the customer wants to buy a house, you should:", ["Force an OD", "Move the conversation to a home loan requirement", "Promise an OD limit", "Skip the city"], 1, "Product must match the need."),
        ("Security, if the lender asks for it, is:", ["Always waived", "Decided by the lender", "A DSA fee", "Optional decoration"], 1, "Do not promise an unsecured OD."),
        ("Missing bank statements should be:", ["Invented", "Recorded as pending", "Replaced by a verbal promise", "Ignored"], 1, "Do not fabricate banking."),
        ("The next step is:", ["Say the OD is live", "Pass KYC and statements to the partner", "Collect a fee", "Mark disbursed"], 1, "The facility starts only after lender sanction."),
    ]),
    "mutual-fund-basics": _quiz("Mutual Fund Basics", "MF Certified", 200, [
        ("A mutual fund conversation should first ask:", ["A promised return", "The goal, time horizon, and city", "A home loan amount", "A credit card PIN"], 1, "Suitability starts with goal and horizon."),
        ("Mutual fund returns are:", ["Guaranteed by RupeeDial", "Market-linked and not guaranteed", "Fixed like a loan EMI", "Paid by the DSA"], 1, "Never promise a return."),
        ("A SIP is:", ["A loan EMI", "A way to invest a fixed amount at regular intervals, as the scheme allows", "A credit card limit", "An insurance claim"], 1, "SIP is an investment method, not a loan."),
        ("RupeeDial on this enquiry is:", ["The fund house", "A platform that routes the investment enquiry", "SEBI", "The registrar"], 1, "Do not present RupeeDial as the AMC."),
        ("You should not:", ["Ask the goal", "Recommend a scheme as guaranteed profit", "Collect KYC for the partner", "Explain that values can fall"], 1, "No guaranteed-profit pitch."),
        ("KYC for mutual funds is:", ["Optional", "Required before investment, as the industry process requires", "Replaced by a verbal promise", "Needed only after profit"], 1, "No KYC, no investment processing."),
        ("A customer who needs money next month for rent should usually hear:", ["Put it all in equity for sure profit", "A short cash need is different from a long-term investment", "Returns are guaranteed", "Skip KYC"], 1, "Horizon must match the need."),
        ("Past performance should be described as:", ["A promise of future return", "History, not a guarantee", "A RupeeDial commitment", "A loan sanction"], 1, "Past numbers do not guarantee future results."),
        ("Risk questions matter because:", ["They decorate the form", "The product should fit the customer's ability to bear loss", "They replace KYC", "They set the DSA badge"], 1, "Do not push a product that ignores risk capacity."),
        ("The next step after a clear investment enquiry is:", ["Promise profit", "Pass KYC and goal details to the partner", "Collect a fee for guaranteed return", "Mark the lead disbursed"], 1, "Investment processing is not a loan disbursal."),
    ]),
    "compliance-fairlending": _quiz("Compliance & Fair Lending", "Compliance Verified", 150, [
        ("A promotional call to a number on DND should be:", ["Made anyway", "Avoided unless a valid consent or exemption applies", "Made only at night", "Made if the call is short"], 1, "Respect DND and consent rules."),
        ("Aadhaar handling should follow:", ["Share it in a WhatsApp group", "Collect only what is needed and protect the copy", "Post it online", "Print extra copies for the office wall"], 1, "Identity papers are not marketing material."),
        ("Promising 100% approval is:", ["Good sales", "Mis-selling", "Required", "A compliance best practice"], 1, "Only the lender or insurer decides."),
        ("Taking cash from a customer to speed up sanction is:", ["Allowed", "Not allowed", "Allowed below a small amount", "Allowed with a receipt"], 1, "Never take a customer fee for approval."),
        ("Customer data may be used:", ["For any new campaign", "For the purpose the customer was told and agreed to", "If it is in a spreadsheet", "Only by the IT team without record"], 1, "Purpose and consent matter."),
        ("If documents look fake, you should:", ["Process them", "Stop and report", "Edit them", "Ask for a fee"], 1, "Do not process suspected forgery."),
        ("RupeeDial should be described as:", ["A bank", "A platform that connects the customer requirement to partners and lenders", "An NBFC", "An insurer"], 1, "Do not claim RupeeDial is a bank, NBFC, or insurer."),
        ("A Key Fact conversation should stay with:", ["Invented charges", "The lender's disclosed cost and terms", "The DSA's personal fee", "A verbal guarantee"], 1, "Do not invent charges. Use the lender's disclosure."),
        ("Call recording and customer data should be:", ["Forwarded to personal groups", "Kept inside the approved work process", "Posted online", "Sold"], 1, "Work data stays in the work system."),
        ("If a customer asks you to hide income or a disease, you should:", ["Agree", "Refuse", "Leave the field blank", "Change the document"], 1, "Never help submit a false file."),
    ]),
    "sales-fundamentals": _quiz("Sales Fundamentals", "Sales Pro", 180, [
        ("A first call should open with:", ["The rate", "Your name, RupeeDial, and why you are calling", "A document demand", "A promise of approval"], 1, "Identity and purpose come first."),
        ("An open question is:", ["Do you need a loan?", "What is the money needed for?", "Is your salary above a number?", "Yes or no?"], 1, "Open questions reveal the real need."),
        ("If the customer says send details on WhatsApp, you should:", ["End the file", "Send a short summary and fix a callback", "Send twenty messages", "Promise approval in the chat"], 1, "A summary plus a time keeps the file moving."),
        ("Every call should end with:", ["No plan", "A confirmed next step and time", "A guaranteed rate", "A discount"], 1, "Next step and time prevent a dead lead."),
        ("CRM should be updated:", ["Once a month", "After the call, with status and next action", "Only if the loan is sanctioned", "Never"], 1, "The next person needs the true status."),
        ("Speed to lead means:", ["Talking fast", "Contacting a new enquiry quickly", "Calling only at night", "Closing in one call"], 1, "Fresh enquiries go cold if ignored."),
        ("An objection should be handled by:", ["Arguing", "Listening, clarifying, then answering", "Ignoring it", "Promising approval"], 1, "Understand the concern before answering."),
        ("The useful sales result is:", ["Number of calls only", "A complete file that can move to the partner", "Talk time only", "Messages sent only"], 1, "Activity without a clean file does not help the customer."),
        ("You should not:", ["Confirm city and product", "Promise sanction to keep the customer on the call", "Fix a callback", "Note the requirement"], 1, "A false promise creates a complaint later."),
        ("If the customer is busy, you should:", ["Keep pitching", "Ask for a better time and log it", "Mark disbursed", "Delete the lead"], 1, "Respect the time and keep the follow-up."),
    ]),
}


def get_quiz(slug: str) -> dict | None:
    return QUIZZES.get(slug)


def _sign(payload: str) -> str:
    return hmac.new(settings.jwt_secret.encode(), payload.encode(), hashlib.sha256).hexdigest()


def issue_attempt(slug: str) -> tuple[list[dict], str]:
    quiz = QUIZZES[slug]
    rng = secrets.SystemRandom()
    orders: list[list[int]] = []
    public: list[dict] = []
    for index, question in enumerate(quiz["questions"]):
        order = list(range(len(question[1])))
        rng.shuffle(order)
        orders.append(order)
        public.append({
            "index": index,
            "question": question[0],
            "options": [question[1][choice] for choice in order],
        })
    payload = base64.urlsafe_b64encode(
        json.dumps({"slug": slug, "orders": orders}, separators=(",", ":")).encode()
    ).decode()
    return public, f"{payload}.{_sign(payload)}"


def read_attempt(slug: str, token: str) -> list[list[int]]:
    try:
        payload, signature = token.split(".", 1)
    except ValueError as exc:
        raise ValueError("Quiz attempt expired. Reload the quiz.") from exc
    if not hmac.compare_digest(signature, _sign(payload)):
        raise ValueError("Quiz attempt expired. Reload the quiz.")
    try:
        data = json.loads(base64.urlsafe_b64decode(payload.encode()).decode())
    except Exception as exc:
        raise ValueError("Quiz attempt expired. Reload the quiz.") from exc
    if data.get("slug") != slug or not isinstance(data.get("orders"), list):
        raise ValueError("Quiz attempt expired. Reload the quiz.")
    orders = data["orders"]
    questions = QUIZZES[slug]["questions"]
    if len(orders) != len(questions):
        raise ValueError("Quiz attempt expired. Reload the quiz.")
    for order, question in zip(orders, questions, strict=True):
        if sorted(order) != list(range(len(question[1]))):
            raise ValueError("Quiz attempt expired. Reload the quiz.")
    return orders


def public_questions(slug: str) -> list[dict]:
    questions, _token = issue_attempt(slug)
    return questions


def grade(slug: str, answers: list[int], orders: list[list[int]] | None = None) -> dict:
    quiz = QUIZZES[slug]
    questions: list[Q] = quiz["questions"]
    correct = 0
    review = []
    for index, question in enumerate(questions):
        order = orders[index] if orders else list(range(len(question[1])))
        shown = [question[1][choice] for choice in order]
        correct_shown = order.index(question[2])
        chosen = answers[index] if index < len(answers) else None
        if chosen == correct_shown:
            correct += 1
        review.append({
            "question": question[0],
            "options": shown,
            "correct_index": correct_shown,
            "your_index": chosen,
            "explanation": question[3],
        })
    total = len(questions)
    score = round(correct * 100 / total) if total else 0
    return {"correct": correct, "total": total, "score_percent": score, "passed": score >= PASS_PERCENT, "review": review}
