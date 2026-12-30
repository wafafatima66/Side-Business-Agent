"""The public Privacy Policy and Terms of Service. login.py opens these addresses without a password.

Keep them true: when the project starts to store or send something new, change the words and the date here.
"""
from fastapi import APIRouter
from fastapi.responses import HTMLResponse, RedirectResponse

PRIVACY, TERMS = "/privacy-policy", "/term-of-service"
PAGES = {PRIVACY, TERMS, "/terms-of-service"}
UPDATED = "December 30, 2026"
CONTACT = "https://www.codecraftspace.com/contact"

router = APIRouter()

_LAYOUT = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__ · Side Business Backstage</title><style>
*{box-sizing:border-box}body{margin:0;background:#f7f7fb;color:#1c1b22;font:16px/1.65 system-ui,sans-serif}
main{max-width:720px;margin:0 auto;padding:40px 20px 64px}h1{font-size:30px;line-height:1.2;margin:0 0 6px}h2{font-size:19px;margin:32px 0 6px}
p,ul{margin:0 0 12px}ul{padding-left:22px}li{margin-bottom:6px}a{color:#5b21d6}a:focus-visible{outline:3px solid #c4b1f5;outline-offset:2px}
.small{color:#5d5b6b;font-size:14px}footer{margin-top:40px;padding-top:16px;border-top:1px solid #e1e0ea}footer a{margin-right:18px}</style></head>
<body><main><p class="small">Side Business Backstage</p><h1>__TITLE__</h1><p class="small">Last updated: __UPDATED__</p>__BODY__
<footer class="small"><a href="/privacy-policy">Privacy Policy</a><a href="/term-of-service">Terms of Service</a><a href="__CONTACT__">Contact</a></footer></main></body></html>"""

_PRIVACY = """
<p>Side Business Backstage is a private dashboard that Fatima Amir uses to run four small businesses: Code Craft Space, My Product Shelf, Patchlet and Fun Factory. Only the owner can sign in to it. It also stores data that these websites and apps send to it. This page explains what that data is and what happens to it.</p>
<h2>Google user data</h2>
<p>The owner can connect a Google account to show search numbers in the dashboard. The dashboard then gets:</p>
<ul><li>the email address of that Google account, to show which account is connected</li>
<li>read-only access to Google Search Console: clicks, impressions, average position, search terms and pages of the owner's own websites</li></ul>
<p>This data is only used to show reports to the owner. It is not sold, not used for advertising, not shared with other people or companies, and not sent to AI models. The access token and the numbers are kept on the owner's computer and on the dashboard's web server. The dashboard never sees the Google password.</p>
<p>Access can be ended at any time with Sign out on the dashboard's Connections page, which deletes the token, or in the <a href="https://myaccount.google.com/connections">Google Account settings</a>.</p>
<p>Side Business Backstage's use and transfer to any other app of information received from Google APIs adheres to the <a href="https://developers.google.com/terms/api-services-user-data-policy">Google API Services User Data Policy</a>, including the Limited Use requirements.</p>
<h2>Data from the websites and apps</h2>
<ul><li><b>Contact forms:</b> what you type in, such as your name, email address, phone number, company and message. A message from the Patchlet app can also include the app version, the device model and your account.</li>
<li><b>My Product Shelf:</b> your email address, your password in a scrambled form that can't be read back, your shop's details, your products, and any request for more products. Shops and products are public, as that is what the service is for. Your email address isn't shown on your shop.</li>
<li><b>Patchlet:</b> your email address, name and profile picture, your journal pages, the days you made a page, your downloads and your streak. Your journal isn't shown in the dashboard or to other people. If you join the leaderboard, other people see your nickname and streak.</li>
<li><b>Signing in:</b> a cookie that keeps you signed in. When someone tries to sign in to the dashboard, their IP address is kept for a short time to stop password guessing.</li></ul>
<p>The websites and apps can have their own privacy policy with more details, for example about their visitor statistics.</p>
<h2>How the data is used</h2>
<p>Only to provide these services, answer messages, keep the services safe and see how they are used. The data is not sold.</p>
<h2>Who else handles it</h2>
<ul><li>the web hosting company that runs the server and database</li><li>Google, for Search Console and Google Analytics, and Firebase for signing in to Patchlet</li><li>Vercel, which hosts the websites and My Product Shelf's product photos</li></ul>
<p>AI models are used to help write blog posts and social media content. Contact messages, accounts, journals and Google data are not sent to them. Data can also be shared when the law requires it.</p>
<h2>How long it is kept</h2>
<p>Messages are kept until they are no longer needed. Account data is kept while the account exists. Deleting your account in Patchlet deletes your journal and activity from this server. For anything else, ask for deletion through the contact page.</p>
<h2>Your choices</h2>
<p>You can ask to see, correct or delete the data about you. Use the <a href="__CONTACT__">contact page</a> and say which website or app it is about.</p>
<h2>Safety and children</h2>
<p>Connections are encrypted, and the dashboard is protected by a password. No system is perfectly safe, but access is limited to what is needed. These services are not meant for children under 13. If you think a child has sent data, please get in touch and it will be deleted.</p>
<h2>Changes</h2>
<p>When this policy changes, the new version is published here with a new date.</p>
"""

_TERMS = """
<p>These terms are for Side Business Backstage, the private dashboard and server that Fatima Amir runs for Code Craft Space, My Product Shelf, Patchlet and Fun Factory. By using it, directly or through one of these websites or apps, you agree to them.</p>
<h2>The service</h2>
<p>The dashboard is only for its owner. There is no public sign-up for it. The server behind it stores contact messages, blog posts, My Product Shelf accounts and shops, and Patchlet journals. A website or app can have extra terms of its own.</p>
<h2>Your account</h2>
<p>If you have an account with My Product Shelf or Patchlet, keep your password safe and give correct details. You are responsible for what happens in your account.</p>
<h2>What isn't allowed</h2>
<ul><li>breaking the law, or harming, misleading or harassing others</li><li>uploading or selling things you have no right to</li><li>sending spam or harmful software</li>
<li>trying to get into the dashboard or other people's accounts, or overloading the service</li></ul>
<p>Content or accounts that break these rules can be removed.</p>
<h2>Your content</h2>
<p>What you write, upload or make stays yours. You allow the service to store it and show it as far as needed to work, for example to show your shop to visitors.</p>
<h2>Shops on My Product Shelf</h2>
<p>Sellers are responsible for their own products, prices and sales. Buying and selling happens between the seller and the buyer. This service is not part of the sale.</p>
<h2>Google and other services</h2>
<p>The service uses other companies' services, such as Google. Their own terms apply to those. How Google data is used is described in the <a href="/privacy-policy">Privacy Policy</a>.</p>
<h2>No guarantees</h2>
<p>The service is provided as it is. It may change, have mistakes, or be unavailable at times. Please keep your own copy of anything important. As far as the law allows, the owner is not liable for indirect losses or lost data, sales or profits. Nothing here limits rights that the law gives you.</p>
<h2>Ending and changes</h2>
<p>You can stop using the service at any time. The service or these terms can change. The newest version is always on this page, with its date.</p>
<h2>Contact</h2>
<p>Questions? Use the <a href="__CONTACT__">contact page</a>.</p>
"""


def _page(title: str, body: str) -> HTMLResponse:
    text = _LAYOUT.replace("__TITLE__", title).replace("__BODY__", body).replace("__UPDATED__", UPDATED).replace("__CONTACT__", CONTACT)
    return HTMLResponse(text, headers={"Cache-Control": "public, max-age=300"})


@router.api_route(PRIVACY, methods=["GET", "HEAD"], include_in_schema=False)
def privacy():
    return _page("Privacy Policy", _PRIVACY)


@router.api_route(TERMS, methods=["GET", "HEAD"], include_in_schema=False)
def terms():
    return _page("Terms of Service", _TERMS)


@router.get("/terms-of-service", include_in_schema=False)
def terms_usual_spelling():
    return RedirectResponse(TERMS, 308)
