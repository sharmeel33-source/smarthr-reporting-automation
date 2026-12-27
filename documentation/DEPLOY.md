# Deploy to Streamlit Community Cloud

Status: **deployed** at <https://smarthr-sharmeel.streamlit.app>. On 28 December 2026 an automated browser test ran on the live app: upload, every module, and the Excel and PDF downloads, plus the three samples' figures.

## Steps to deploy it again
1. Go to <https://share.streamlit.io> and sign in with GitHub.
2. Click **Create app** (upper right), then **Yup, I have an app**.
3. Repository `sharmeel33-source/smarthr-reporting-automation`, branch `main`, main file `app.py`.
4. Optional: choose an **App URL**.
5. Click **Advanced settings**, set **Python version** to **3.12**, leave **Secrets** empty, click **Save**.
6. Click **Deploy** and wait a few minutes.

## Check the live app after a change
If a code change in `src/` or `dashboard/` does not show up, the server is still holding the old module. Open **Manage app** (lower right) and choose **Reboot app**.

1. **Try with sample data** (clean sample): headcount 426, attrition 23.8%.
2. Choose the REAL sample: headcount 4,890, deferred resignations 1,610.
3. Upload `data/raw/messy_sample.xlsx`: 261 problems are listed.
4. **Automated Reporting**: download the PDF and the Excel report and open both.
5. Open the link in a private window: no data from your session appears.

If the build fails, open the log at the lower right of the app page (**Manage app**) and copy the error.

## Notes
- No secrets, database or paid service is needed. Uploads are limited to 10 MB (`.streamlit/config.toml`).
- The demo has no login. Keep the warning against uploading real employee data.
