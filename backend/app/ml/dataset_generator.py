import random
from typing import Dict, List, Tuple

# Training templates and held-out evaluation templates intentionally use
# DISJOINT merchant names and narrative formats so evaluation has ZERO leakage.

TRAIN_SAMPLES: Dict[str, List[Tuple[str, str, float, str]]] = {
    "Food & Dining": [
        ("UPI/412981234561/SWIGGY/swiggy@icici/Food order", "Swiggy", 420.0, "debit"),
        ("UPI/982341112233/ZOMATO/zomato@okhdfcbank/Dinner", "Zomato", 580.0, "debit"),
        ("POS 432190XXXXXX1122 DOMINOS PIZZA BANGALORE", "Dominos Pizza", 650.0, "debit"),
        ("UPI/556677889900/STARBUCKS COFFEE/coffee@ybl", "Starbucks", 340.0, "debit"),
        ("POS CHAI POINT KORAMANGALA BENGALURU", "Chai Point", 180.0, "debit"),
        ("UPI/334455667788/HALDIRAMS SNACKS/haldirams@okaxis", "Haldirams", 290.0, "debit"),
        ("MCDONALDS INDIA POS MUMBAI", "McDonalds", 399.0, "debit"),
        ("UPI/778899001122/DARSHINI TIFFIN CENTRE/tiffin@ybl", "Darshini Tiffin", 120.0, "debit"),
        ("BURGER KING DRIVE THRU CARD TXN", "Burger King", 460.0, "debit"),
        ("UPI/223344556677/BIKANERVALA RESTRO/bikaner@okicici", "Bikanervala", 510.0, "debit"),
    ],
    "Shopping": [
        ("UPI/112233445566/AMAZON PAY INDIA/amazon@apl", "Amazon India", 1899.0, "debit"),
        ("POS FLIPKART INTERNET PVT LTD", "Flipkart", 2499.0, "debit"),
        ("UPI/998877665544/MYNTRA DESIGNS/myntra@okaxis", "Myntra", 1650.0, "debit"),
        ("POS ZARA RETAIL INDIA MUMBAI", "Zara", 4200.0, "debit"),
        ("UPI/667788990011/NYKAA E RETAIL/nykaa@ybl", "Nykaa", 950.0, "debit"),
        ("CROMA ELECTRONICS RETAIL STORE POS", "Croma", 7999.0, "debit"),
        ("UPI/443322110099/MEESHO SHOPPING/meesho@oksbi", "Meesho", 649.0, "debit"),
        ("DECATHLON SPORTS INDIA POS", "Decathlon", 2150.0, "debit"),
        ("WESTSIDE TRENT APPAREL CARD PURCHASE", "Westside", 3100.0, "debit"),
    ],
    "Transportation": [
        ("UPI/887766554433/UBER INDIA SYSTEMS/uber@axisbank", "Uber", 245.0, "debit"),
        ("UPI/121212343434/OLA CABS/olacabs@ybl", "Ola Cabs", 190.0, "debit"),
        ("UPI/565656787878/RAPIDO BIKE TAXI/rapido@okicici", "Rapido", 75.0, "debit"),
        ("BANGALORE METRO RAIL NCMCMETRO POS", "Namma Metro", 120.0, "debit"),
        ("INDIAN OIL PETROL PUMP FUEL POS", "Indian Oil", 1500.0, "debit"),
        ("HPCL FUEL STATION CARD PAYMENT", "HPCL Fuel", 2000.0, "debit"),
        ("FASTAG TOLL PLAZA RECHARGE NHAI", "FASTag Toll", 500.0, "debit"),
        ("DMRC DELHI METRO SMART CARD TOPUP", "Delhi Metro", 200.0, "debit"),
    ],
    "Housing & Rent": [
        ("NEFT/000918273645/RAMESH KUMAR/HOUSE RENT OCT", "Ramesh Kumar", 18000.0, "debit"),
        ("IMPS/908070605040/FLAT RENT MONTHLY/LANDLORD", "Flat Rent", 22000.0, "debit"),
        ("UPI/314159265358/NOBROKER PAY RENT/nobroker@icici", "NoBroker Rent", 16500.0, "debit"),
        ("MYGATE SOCIETY MAINTENANCE FEE", "MyGate Society", 3500.0, "debit"),
        ("APARTMENT MAINTENANCE CHARGES MONTHLY", "Society Maintenance", 2800.0, "debit"),
        ("CRED RENT PAY PROPERTY OWNER", "CRED Rent", 20000.0, "debit"),
        ("PG HOSTEL ACCOMMODATION MONTHLY FEE", "PG Hostel", 9500.0, "debit"),
    ],
    "Utilities": [
        ("UPI/717273747576/BESCOM ELECTRICITY BILL/bescom@ybl", "BESCOM", 1450.0, "debit"),
        ("BBPS/AIRTEL POSTPAID MOBILE BILL", "Airtel Mobile", 599.0, "debit"),
        ("JIO FIBER BROADBAND INTERNET RECHARGE", "JioFiber", 999.0, "debit"),
        ("TATA POWER ELECTRICITY BILL PAYMENT", "Tata Power", 2100.0, "debit"),
        ("INDANE LPG GAS CYLINDER BOOKING", "Indane Gas", 903.0, "debit"),
        ("ACT FIBERNET BROADBAND MONTHLY BILL", "ACT Fibernet", 1080.0, "debit"),
        ("BWSSB WATER BILL PAYMENT BBPS", "BWSSB Water", 420.0, "debit"),
        ("VI VODAFONE IDEA PREPAID RECHARGE", "Vodafone Idea", 299.0, "debit"),
    ],
    "Healthcare": [
        ("UPI/818283848586/APOLLO PHARMACY/apollo@okaxis", "Apollo Pharmacy", 680.0, "debit"),
        ("POS 1MG TECHNOLOGIES MEDICINE ORDER", "Tata 1mg", 1120.0, "debit"),
        ("FORTIS HOSPITAL OPD CONSULTATION", "Fortis Hospital", 1500.0, "debit"),
        ("DR LAL PATHLABS DIAGNOSTIC TEST", "Dr Lal PathLabs", 1850.0, "debit"),
        ("MEDPLUS CHEMIST AND DRUGGIST POS", "MedPlus", 430.0, "debit"),
        ("MANIPAL HOSPITAL CLINIC CHECKUP", "Manipal Hospital", 2200.0, "debit"),
        ("NETMEDS ONLINE PHARMACY ORDER", "Netmeds", 790.0, "debit"),
    ],
    "Education": [
        ("COURSERA ONLINE COURSE FEE CARD", "Coursera", 3200.0, "debit"),
        ("UDEMY COURSE PURCHASE TECH SKILLS", "Udemy", 549.0, "debit"),
        ("COLLEGE SEMESTER TUITION FEE NEFT", "University Tuition", 28000.0, "debit"),
        ("CROSSWORD BOOKSTORE TEXTBOOKS POS", "Crossword Books", 890.0, "debit"),
        ("NPTEL EXAM REGISTRATION FEE UPI", "NPTEL", 1000.0, "debit"),
        ("UNACADEMY PLUS SUBSCRIPTION STUDY", "Unacademy", 2499.0, "debit"),
        ("BYJUS EXAM PREP STUDY MATERIAL", "Exam Prep", 1500.0, "debit"),
    ],
    "Entertainment": [
        ("UPI/919293949596/BOOKMYSHOW TICKETS/bms@ybl", "BookMyShow", 640.0, "debit"),
        ("PVR INOX CINEMAS MULTIPLEX POS", "PVR Cinemas", 850.0, "debit"),
        ("STEAM GAMES DIGITAL STORE PURCHASE", "Steam Games", 1199.0, "debit"),
        ("PLAYSTATION NETWORK STORE INDIA", "PlayStation", 1499.0, "debit"),
        ("WONDERLA AMUSEMENT PARK TICKET", "Wonderla", 1600.0, "debit"),
        ("COMEDY CLUB LIVE SHOW EVENT PASS", "Live Event", 799.0, "debit"),
    ],
    "Travel": [
        ("MAKEMYTRIP FLIGHT BOOKING MUMBAI DEL", "MakeMyTrip", 5400.0, "debit"),
        ("IRCTC RAIL TICKET BOOKING UPI", "IRCTC", 1250.0, "debit"),
        ("INDIGO AIRLINES TICKET BOOKING", "IndiGo Airlines", 4890.0, "debit"),
        ("REDBUS INTERCITY BUS TICKET", "redBus", 890.0, "debit"),
        ("GOIBIBO HOTEL STAY BOOKING", "Goibibo", 3600.0, "debit"),
        ("OYO ROOMS STAY PAYMENT POS", "OYO Rooms", 1800.0, "debit"),
        ("AIRBNB ACCOMMODATION BOOKING", "Airbnb", 6200.0, "debit"),
    ],
    "Groceries": [
        ("UPI/616263646566/BLINKIT GROCERY/blinkit@icici", "Blinkit", 485.0, "debit"),
        ("UPI/626364656667/ZEPTO INSTANT GROCERY/zepto@ybl", "Zepto", 360.0, "debit"),
        ("BIGBASKET SUPERMARKET ORDER", "BigBasket", 1420.0, "debit"),
        ("DMART AVENUE SUPERMARTS POS", "DMart", 2650.0, "debit"),
        ("RELIANCE SMART BAZAAR GROCERY POS", "Reliance Smart", 1890.0, "debit"),
        ("SWIGGY INSTAMART GROCERIES UPI", "Swiggy Instamart", 530.0, "debit"),
        ("LOCAL DAIRY MILK VEGETABLES MARKET", "Dairy & Vegetables", 240.0, "debit"),
    ],
    "Subscriptions": [
        ("NETFLIX INDIA MONTHLY PLAN CARD", "Netflix", 649.0, "debit"),
        ("SPOTIFY INDIA PREMIUM AUTOPAY", "Spotify", 119.0, "debit"),
        ("AMAZON PRIME MEMBERSHIP RENEWAL", "Amazon Prime", 299.0, "debit"),
        ("APPLE ICLOUD STORAGE MONTHLY", "Apple iCloud", 75.0, "debit"),
        ("GOOGLE ONE CLOUD STORAGE PLAN", "Google One", 130.0, "debit"),
        ("DISNEY PLUS HOTSTAR SUBSCRIPTION", "Disney+ Hotstar", 299.0, "debit"),
        ("YOUTUBE PREMIUM FAMILY PLAN", "YouTube Premium", 189.0, "debit"),
        ("CHATGPT PLUS OPENAI SUBSCRIPTION", "OpenAI ChatGPT", 1650.0, "debit"),
    ],
    "Insurance": [
        ("LIC INDIA LIFE INSURANCE PREMIUM", "LIC India", 4500.0, "debit"),
        ("HDFC ERGO HEALTH INSURANCE RENEWAL", "HDFC Ergo", 6800.0, "debit"),
        ("ICICI LOMBARD MOTOR VEHICLE POLICY", "ICICI Lombard", 5200.0, "debit"),
        ("POLICYBAZAAR TERM LIFE PREMIUM", "PolicyBazaar", 2100.0, "debit"),
        ("STAR HEALTH INSURANCE ANNUAL PLAN", "Star Health", 8500.0, "debit"),
        ("ACKO CAR INSURANCE RENEWAL UPI", "Acko Insurance", 3900.0, "debit"),
    ],
    "Investments": [
        ("ZERODHA BROKING EQUITY FUND TRANSFER", "Zerodha", 10000.0, "debit"),
        ("GROWW MUTUAL FUND SIP NACH", "Groww SIP", 5000.0, "debit"),
        ("KUVERA DIRECT MUTUAL FUND SIP", "Kuvera", 3000.0, "debit"),
        ("COIN BY ZERODHA SIP INVESTMENT", "Zerodha Coin", 4000.0, "debit"),
        ("PPF PUBLIC PROVIDENT FUND DEPOSIT", "PPF Deposit", 5000.0, "debit"),
        ("NPS NATIONAL PENSION SYSTEM CONTRIBUTION", "NPS Tier 1", 3500.0, "debit"),
        ("UPSTOX SECURITIES TRADING DEPOSIT", "Upstox", 7500.0, "debit"),
    ],
    "ATM Withdrawals": [
        ("ATM CASH WITHDRAWAL HDFC KORAMANGALA", "ATM Withdrawal", 3000.0, "debit"),
        ("NFS ATM WDL SBI CONNAUGHT PLACE", "SBI ATM", 5000.0, "debit"),
        ("ATM WDL ICICI BANK BRANCH CASH", "ICICI ATM", 2000.0, "debit"),
        ("AXIS BANK ATM CASH DISPENSE", "Axis ATM", 4000.0, "debit"),
        ("CASH WDL AT ATM TERMINAL 8921", "ATM Cash", 1500.0, "debit"),
    ],
    "Transfers": [
        ("UPI/515253545556/SELF TRANSFER SAVINGS/self@oksbi", "Self Transfer", 10000.0, "debit"),
        ("NEFT INTERNAL ACCOUNT FUND TRANSFER", "Internal Transfer", 15000.0, "debit"),
        ("IMPS TRANSFER TO OWN KOTAK ACCOUNT", "Own Account Transfer", 8000.0, "debit"),
        ("UPI/313233343536/ANANYA SHARMA/FRIEND SETTLEMENT", "Ananya Sharma", 1200.0, "debit"),
        ("NEFT FAMILY SUPPORT TRANSFER MOM", "Family Transfer", 6000.0, "debit"),
        ("SPLITWISE SETTLEMENT UPI TRANSFER", "Friend Transfer", 750.0, "debit"),
    ],
    "Income": [
        ("NEFT/ACME TECH SOLUTIONS PVT LTD/SALARY OCT", "Acme Tech Salary", 75000.0, "credit"),
        ("IMPS/MONTHLY PAYROLL SALARY CREDIT", "Monthly Salary", 62000.0, "credit"),
        ("NEFT FREELANCE CONSULTING INVOICE PAYOUT", "Freelance Payout", 18000.0, "credit"),
        ("SAVINGS BANK QUARTERLY INTEREST CREDIT", "Bank Interest", 840.0, "credit"),
        ("DIVIDEND CREDIT EQUITY SHARES ECS", "Dividend Credit", 1250.0, "credit"),
        ("INTERNSHIP STIPEND CREDIT UNIVERSITY", "Stipend Credit", 15000.0, "credit"),
        ("TAX REFUND INCOME TAX DEPT CREDIT", "Tax Refund", 4200.0, "credit"),
    ],
    "Other": [
        ("BANK SMS ALERT CHARGES QUARTERLY", "Bank Charges", 59.0, "debit"),
        ("DEBIT CARD ANNUAL MAINTENANCE FEE", "Card Annual Fee", 590.0, "debit"),
        ("MISCELLANEOUS HARDWARE REPAIR SHOP", "Hardware Store", 450.0, "debit"),
        ("LAUNDRY DRY CLEANING SERVICE UPI", "Dry Cleaning", 320.0, "debit"),
        ("SALON HAIRCUT GROOMING PARLOUR", "Salon Service", 500.0, "debit"),
        ("COURIER PARCEL DISPATCH CHARGES", "Courier Service", 220.0, "debit"),
    ],
}

# Disjoint evaluation dataset using completely different merchant names & phrasings
EVAL_SAMPLES: Dict[str, List[Tuple[str, str, float, str]]] = {
    "Food & Dining": [
        ("UPI/991100223344/EATCLUB KITCHEN/eatclub@ybl", "EatClub", 360.0, "debit"),
        ("POS KEVENTERS MILKSHAKES MALL", "Keventers", 280.0, "debit"),
        ("UPI/882200334455/BARBEQUE NATION/bbqnation@okaxis", "Barbeque Nation", 1850.0, "debit"),
        ("SUBWAY SANDWICH OUTLET CARD TXN", "Subway", 310.0, "debit"),
        ("THIRD WAVE COFFEE ROASTERS POS", "Third Wave Coffee", 410.0, "debit"),
    ],
    "Shopping": [
        ("POS AJIO FASHION ONLINE RELIANCE", "Ajio", 1999.0, "debit"),
        ("UPI/773300445566/TATACLIQ LUXURY/tatacliq@icici", "Tata CLiQ", 3250.0, "debit"),
        ("LIFESTYLE STORES GARMENTS POS", "Lifestyle", 2800.0, "debit"),
        ("IKEA INDIA FURNITURE STORE CARD", "IKEA", 5400.0, "debit"),
        ("PANTALOONS FASHION RETAIL POS", "Pantaloons", 1750.0, "debit"),
    ],
    "Transportation": [
        ("UPI/664400556677/BLUSMART EV CAB/blusmart@okhdfc", "BluSmart", 320.0, "debit"),
        ("BHARAT PETROLEUM BPCL FUEL POS", "BPCL Fuel", 1800.0, "debit"),
        ("NAMMA YATRI AUTO RIDE UPI", "Namma Yatri", 110.0, "debit"),
        ("CHENNAI METRO RAIL CMRL CARD", "Chennai Metro", 90.0, "debit"),
        ("SHELL PETROL STATION DIESEL POS", "Shell Fuel", 2200.0, "debit"),
    ],
    "Housing & Rent": [
        ("NEFT/776655443322/VIKRAM PATEL/MONTHLY LEASE RENT", "Vikram Patel", 21000.0, "debit"),
        ("HOUSEHOLD FLAT DEPOSIT AND RENT IMPS", "House Lease", 19500.0, "debit"),
        ("ADDA APARTMENT ASSOCIATION MAINTENANCE", "ADDA Society", 3100.0, "debit"),
        ("NESTAWAY RENTAL ACCOMMODATION PAY", "NestAway", 14000.0, "debit"),
    ],
    "Utilities": [
        ("MAHADISCOM MSEDCL POWER BILL BBPS", "MSEDCL Power", 1680.0, "debit"),
        ("HATHWAY CABLE BROADBAND INTERNET", "Hathway", 850.0, "debit"),
        ("BHARAT GAS HP LPG CYLINDER UPI", "HP Gas", 910.0, "debit"),
        ("BSNL POSTPAID TELECOM BILL PAY", "BSNL Telecom", 499.0, "debit"),
        ("ADANI ELECTRICITY MUMBAI BILL", "Adani Electricity", 2400.0, "debit"),
    ],
    "Healthcare": [
        ("PHARMEASY ONLINE MEDICINE ORDER", "PharmEasy", 740.0, "debit"),
        ("NARAYANA HEALTH CLINIC CONSULT", "Narayana Health", 1200.0, "debit"),
        ("THYROCARE LAB DIAGNOSTICS BLOOD TEST", "Thyrocare", 1499.0, "debit"),
        ("PRACTO CLINIC APPOINTMENT FEE", "Practo", 600.0, "debit"),
        ("ASTER HOSPITAL PHARMACY POS", "Aster Pharmacy", 920.0, "debit"),
    ],
    "Education": [
        ("EDX CERTIFICATE COURSE PAYMENT", "edX", 4100.0, "debit"),
        ("SCALER ACADEMY WORKSHOP FEE", "Scaler", 2999.0, "debit"),
        ("SAPNA BOOK HOUSE ACADEMIC BOOKS", "Sapna Books", 760.0, "debit"),
        ("INSTITUTE EXAM ENTRANCE FEE NEFT", "Institute Fee", 1500.0, "debit"),
    ],
    "Entertainment": [
        ("INOX LEISURE MOVIE TICKET POS", "INOX Movies", 720.0, "debit"),
        ("PAYTM INSIDER CONCERT EVENT PASS", "Paytm Insider", 1299.0, "debit"),
        ("EPIC GAMES STORE PC PURCHASE", "Epic Games", 999.0, "debit"),
        ("IMAGICAA THEME PARK ENTRY TICKET", "Imagicaa", 1900.0, "debit"),
    ],
    "Travel": [
        ("CLEARTRIP AIR TICKET BOOKING", "Cleartrip", 4950.0, "debit"),
        ("VISTARA AIRLINES FLIGHT RESERVATION", "Vistara", 6100.0, "debit"),
        ("ABHIBUS EXPRESS SLEEPER TICKET", "AbhiBus", 1050.0, "debit"),
        ("EASEMYTRIP HOTEL STAY BOOKING", "EaseMyTrip", 3400.0, "debit"),
    ],
    "Groceries": [
        ("JIO MART SUPERMARKET GROCERY", "JioMart", 1180.0, "debit"),
        ("SPENCERS RETAIL HYPERMARKET POS", "Spencers", 1540.0, "debit"),
        ("COUNTRY DELIGHT MILK GROCERY UPI", "Country Delight", 420.0, "debit"),
        ("MORE MEGASTORE SUPERMARKET CARD", "More Supermarket", 2100.0, "debit"),
        ("STAR BAZAAR GROCERY SHOPPING", "Star Bazaar", 1650.0, "debit"),
    ],
    "Subscriptions": [
        ("SONYLIV ANNUAL MEMBERSHIP PLAN", "SonyLIV", 699.0, "debit"),
        ("ZEE5 PREMIUM STREAMING PLAN", "ZEE5", 299.0, "debit"),
        ("MICROSOFT 365 PERSONAL RENEWAL", "Microsoft 365", 489.0, "debit"),
        ("LINKEDIN PREMIUM CAREER PLAN", "LinkedIn Premium", 1599.0, "debit"),
        ("JIOSAAVN PRO MUSIC AUTOPAY", "JioSaavn", 99.0, "debit"),
    ],
    "Insurance": [
        ("MAX LIFE INSURANCE POLICY RENEWAL", "Max Life", 5400.0, "debit"),
        ("BAJAJ ALLIANZ HEALTH POLICY", "Bajaj Allianz", 7200.0, "debit"),
        ("TATA AIA LIFE PROTECTION PLAN", "Tata AIA", 4800.0, "debit"),
        ("DIGIT MOTOR VEHICLE INSURANCE", "Digit Insurance", 3600.0, "debit"),
    ],
    "Investments": [
        ("ANGEL ONE BROKING DEMAT DEPOSIT", "Angel One", 8000.0, "debit"),
        ("ET MONEY MUTUAL FUND SIP", "ET Money", 4500.0, "debit"),
        ("SMALLCASE EQUITY PORTFOLIO BUY", "Smallcase", 6000.0, "debit"),
        ("PAYTM MONEY SIP INVESTMENT", "Paytm Money", 2500.0, "debit"),
    ],
    "ATM Withdrawals": [
        ("ATM CASH WDL KOTAK MAHINDRA", "Kotak ATM", 3500.0, "debit"),
        ("CASH WITHDRAWAL UNION BANK ATM", "Union Bank ATM", 2500.0, "debit"),
        ("CANARA BANK ATM TERMINAL WDL", "Canara ATM", 4000.0, "debit"),
        ("ATM DEBIT CASH INDUSIND", "IndusInd ATM", 1000.0, "debit"),
    ],
    "Transfers": [
        ("IMPS TO OWN SAVINGS ACCOUNT", "Own Savings", 12000.0, "debit"),
        ("UPI/454545676767/ROHIT VERMA/RENT SPLIT", "Rohit Verma", 1500.0, "debit"),
        ("NEFT SELF BANK ACCOUNT TRANSFER", "Self Account", 9000.0, "debit"),
        ("UPI/242424353535/PRIYA NAIR/DINNER SPLIT", "Priya Nair", 650.0, "debit"),
    ],
    "Income": [
        ("NEFT/INFOSYS LIMITED/MONTHLY SALARY", "Infosys Salary", 68000.0, "credit"),
        ("IMPS/CONSULTANCY RETAINER CREDIT", "Consultancy Credit", 24000.0, "credit"),
        ("SAVINGS INTEREST PAID BY BANK", "Interest Paid", 620.0, "credit"),
        ("SCHOLARSHIP GRANT CREDIT DEPT", "Scholarship Grant", 12000.0, "credit"),
    ],
    "Other": [
        ("ANNUAL LOCKER RENT BANK FEE", "Bank Locker Fee", 1500.0, "debit"),
        ("DTDC COURIER PARCEL SERVICE", "DTDC Courier", 180.0, "debit"),
        ("LOCAL TAILOR ALTERATION CHARGES", "Tailor Shop", 350.0, "debit"),
        ("URBAN COMPANY HOME CLEANING", "Urban Company", 699.0, "debit"),
    ],
}


def _augment_records(
    source: Dict[str, List[Tuple[str, str, float, str]]],
    copies_per_template: int,
    seed: int,
) -> List[Dict]:
    rng = random.Random(seed)
    records: List[Dict] = []
    for category, templates in source.items():
        for desc, merchant, base_amt, tx_type in templates:
            for i in range(copies_per_template):
                jitter = rng.uniform(0.85, 1.18)
                amt = round(max(20.0, base_amt * jitter), 2)
                ref = rng.randint(100000000000, 999999999999)
                variant_desc = desc
                if i > 0:
                    # Add realistic varying reference numbers or branch tags without changing template identity
                    variant_desc = f"{desc} REF {ref}"
                records.append(
                    {
                        "description": variant_desc,
                        "merchant": merchant,
                        "amount": amt,
                        "transaction_type": tx_type,
                        "category": category,
                    }
                )
    rng.shuffle(records)
    return records


def generate_training_dataset() -> List[Dict]:
    return _augment_records(TRAIN_SAMPLES, copies_per_template=6, seed=42)


def generate_evaluation_dataset() -> List[Dict]:
    return _augment_records(EVAL_SAMPLES, copies_per_template=3, seed=99)
