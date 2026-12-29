import email, re, sys, time
from email import policy
from email.utils import parseaddr
from pathlib import Path

TRUSTED = "example.com"          # your company domain
LOOKALIKES = {"examp1e.com", "exarnple.com"}
RISKY_FILES = (".exe", ".js", ".scr", ".zip", ".html", ".docm")
INBOX = Path("inbox")

def domain(header):
    return parseaddr(str(header or ""))[1].rpartition("@")[2].lower()

def score(msg):
    reasons = []
    def add(points, why):
        reasons.append((points, why))

    sender, reply = domain(msg["From"]), domain(msg["Reply-To"])
    body = msg.get_body(preferencelist=("plain", "html"))
    text = (str(msg["Subject"] or "") + " " + (body.get_content() if body else "")).lower()

    if sender in LOOKALIKES: add(25, "Look-alike domain")
    if "dmarc=fail" in str(msg["Authentication-Results"] or "").lower(): add(25, "DMARC failed")
    if reply and reply != sender: add(15, "Reply address is different")
    if re.search(r"\b(payment|pay|password)\b", text): add(20, "Asks about payment/password")
    if re.search(r"(new|change[ds]?|update[ds]?) (our )?bank", text): add(30, "Bank detail change")
    links = re.findall(r"https?://([^/\s\"'<>]+)", text)
    if any(h != TRUSTED and not h.endswith("." + TRUSTED) for h in links): add(25, "Unknown link")
    names = [(a.get_filename() or "").lower() for a in msg.iter_attachments()]
    if any(n.endswith(RISKY_FILES) for n in names): add(25, "Risky attachment")

    return sum(p for p, _ in reasons), reasons

def check(path):
    msg = email.message_from_bytes(path.read_bytes(), policy=policy.default)
    total, reasons = score(msg)
    action = "QUARANTINE" if total >= 60 else "WARN" if total >= 30 else "DELIVER"
    print(f"{path.name}: score {total} -> {action}")
    for points, why in reasons:
        print(f"   +{points} {why}")

def make_samples():
    boss = "Boss <boss@example.com>"
    fake = "Boss <boss@examp1e.com>"
    samples = {
        "1_meeting": (boss, "", "Team meeting at 3 pm."),
        "2_fake_boss": (fake, "x@mail.test", "Urgent payment needed today."),
        "3_fake_reset": (fake, "", "Reset your password: http://login.test/reset"),
        "4_supplier": ("Supplier <a@supplier.test>", "", "We changed bank details. Send payment."),
        "5_real_urgent": (boss, "", "Urgent payment needed today."),
    }
    INBOX.mkdir(exist_ok=True)
    for name, (sender, reply, text) in samples.items():
        head = f"From: {sender}\n" + (f"Reply-To: {reply}\n" if reply else "")
        (INBOX / f"{name}.eml").write_text(head + f"Subject: Test\n\n{text}\n")

if __name__ == "__main__":
    INBOX.mkdir(exist_ok=True)
    if "--demo" in sys.argv:
        make_samples()
    seen = set()
    print("Watching 'inbox' folder. Press Ctrl+C to stop.", flush=True)
    try:
        while True:
            for path in sorted(INBOX.glob("*.eml")):
                if path not in seen:
                    check(path)
                    seen.add(path)
            sys.stdout.flush()
            if "--once" in sys.argv:
                break
            time.sleep(2)
    except KeyboardInterrupt:
        print("\nStopped safely.")