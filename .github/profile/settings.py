"""What the profile says. Edit here; the cards redraw on the next push."""

LOGIN = "umitbicici"

# The line at the top of the profile.
STATEMENT = "I build .NET backends and the apps that sit on top of them."

# Under the big number. The number itself comes from data/work.json, which snapshot.py writes.
HEADLINE = "commits, at work and on my own projects"

# The open-source project whose commits are listed, and the author names to look for when a commit was made
# with an e-mail the GitHub account does not know. snapshot.py finds my commits by the same names.
REPO = "synclane-dev/synclane"
REPO_NAME = "SyncLane"
REPO_ABOUT = "A .NET engine for sync jobs against external APIs."
AUTHOR_NAMES = ("umit", "umitbicici", "Ümit Biçici")
COMMITS_SHOWN = 5

# "What I build with": the layers from the screen down, what each is for, and the tools in it.
STACK = [
    ("Web and mobile", "The screens people use it through",
     ["TypeScript", "Angular", "React", "Next.js", "Tailwind CSS", "Flutter", "React Native"]),
    ("Backend", "Services many tenants share",
     ["C#", ".NET", "ASP.NET Core", "EF Core", "SignalR", "Hangfire", "RabbitMQ"]),
    ("Integrations", "Other companies' APIs, kept in sync",
     ["Amazon SP-API", "Walmart", "Shopify", "TikTok Shop", "ShipStation", "EasyPost", "Stripe"]),
    ("Data", "Schemas, queries and caches",
     ["PostgreSQL", "SQL Server", "MySQL", "Oracle", "MongoDB", "Redis"]),
    ("Delivery", "Tested, shipped and watched",
     ["xUnit", "Testcontainers", "Docker", "GitLab CI", "GitHub Actions", "Grafana Loki"]),
]
