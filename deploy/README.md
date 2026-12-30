# Put the app online

This runs the whole app on one small server that you rent. It uses the same containers as your laptop, and adds two: **Caddy** (the front door, with HTTPS) and **backup** (a daily copy of the database).

```
Internet --> Caddy (ports 80 and 443) --> frontend --> backend --> database
```

Only Caddy can be reached from outside. The backend and the database have no open port.

## What it costs

Prices were checked on 30 December 2026. Look again before you pay.

| What | Price |
|---|---|
| [AWS Lightsail](https://aws.amazon.com/lightsail/pricing), 2 GB memory, Linux | $12 a month. **You also pay while the server is stopped.** Only deleting it ends the cost. |
| Automatic snapshots (copies of the whole server) | $0.05 per GB a month |
| Web address from sslip.io or DuckDNS, and the HTTPS certificate | Free |
| Gemini, free tier | Free, with a daily limit. Only for made-up data. |

**New to AWS?** A first-ever account gets [$100 in credits, and up to $100 more](https://aws.amazon.com/free/faqs/) for finishing small tasks. [Lightsail counts](https://docs.aws.amazon.com/lightsail/latest/userguide/amazon-lightsail-frequently-asked-questions-faq-billing-and-account-management.html). The free plan ends after 6 months, or earlier if the credits are used up. AWS then closes the account and deletes it after 90 days, unless you change to a paid plan. So it does not start to charge you by itself.

**Is 2 GB enough?** In a test, all containers together used between 0.7 and 1.1 GB, without the system of the server. The setup also adds 2 GB of slow extra memory on the disk. If the app is still too slow, make a snapshot and start a 4 GB server from it ($24 a month).

## Set it up

1. **Open the AWS account** at https://aws.amazon.com/free. First set a budget alert: search for "Budgets" and choose the zero spend budget. It sends you an email when something costs money.
2. **Make the server.** In [Lightsail](https://lightsail.aws.amazon.com), choose **Create instance**, the region Mumbai, Linux, **OS Only**, Ubuntu 24.04, and the $12 plan.
3. **Networking.** On the server's page, open **Networking**:
   - Attach a **static IP**. Without it, the address can change after a stop.
   - Add a firewall rule for **HTTPS (443)**. HTTP (80) must be open too.
   - Limit **SSH (22)** to your own address. Keep the option for Lightsail's browser SSH turned on.
   - Do not open any other port.
4. **Start the app.** Click **Connect using SSH**. A black window opens. Paste these lines:
   ```
   git clone https://github.com/muskanbahlani/EngineeringOS.git
   cd EngineeringOS
   sudo deploy/setup.sh
   ```
   It asks for the web address and your keys, and then installs everything. For the address, press Enter to use the free one, such as `203.0.113.1.sslip.io`.
5. **Copy the passwords** that it prints, and open the address.
6. **Turn on automatic snapshots** on the server's page, under **Snapshots**. AWS keeps the last 7 days, outside the server.
7. **Add a free uptime checker**, such as UptimeRobot, for `https://YOUR-ADDRESS/health`. It sends you an email if the app is down.

If the browser says that the page is not secure, Caddy could not get a certificate. `sudo docker compose logs caddy` shows why. Many people share sslip.io, so its weekly limit can be full. Then make a free name at https://www.duckdns.org, write it in `.env` as `SITE_ADDRESS`, and run `sudo docker compose up --detach`.

## Visitors

The login page has a button **Try the demo**. It needs no password. Visitors share one account that can look and ask questions, but cannot change documents, decisions or Jira. They also share one daily limit of questions (`DAILY_QUESTIONS`). To remove the button, empty `DEMO_EMAIL` in `.env`.

**Leave `JIRA_WRITE_TOKEN` out on the server.** Then nobody can create Jira tasks from the internet, whatever happens. The setup does not ask for it.

## Every day

Run these in the folder `EngineeringOS` on the server.

| I want to | Command |
|---|---|
| See if everything runs | `sudo docker compose ps` |
| See what went wrong | `sudo docker compose logs --tail 100` |
| Get the newest version | `sudo deploy/update.sh` |
| Go back to before the last update | `sudo deploy/go-back.sh` |
| Make a backup now | `sudo docker compose exec backup bash /backup.sh now` |
| Test the newest backup, without touching the live data | `sudo docker compose exec backup bash /backup.sh test` |
| Put a backup back | `sudo deploy/restore.sh NAME.dump` |

The app keeps the newest 14 daily backups in the folder `backups/`. They are on the same server, so they help after a mistake, but not if the server is lost. The snapshots are for that. **If you delete the server, AWS also deletes its automatic snapshots.**

Going back also puts the old data back, because an old version cannot read a newer database. What people did after the update is lost.

## What this setup does not do

- It is one server. If it is down, the app is down.
- An update stops the app for a short time.
- The count of wrong logins starts again when the backend restarts.
