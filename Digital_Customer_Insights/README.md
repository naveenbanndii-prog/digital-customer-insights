# Digital Customer Insights

A simple dashboard that turns transaction data into customer insights:
KPIs, sales trends, RFM customer segmentation and churn-risk detection.

## Setup
1. Install Python 3.9+
2. Install dependencies:  pip install -r requirements.txt
3. Run the app:          streamlit run app.py
4. Open http://localhost:8501

## Using your own data
Upload a CSV in the sidebar with these columns:
customer_id, order_date, amount, channel, category
(see sample_data.csv for an example). Without an upload, sample data is generated.

## Project files
- app.py            Main application
- requirements.txt  Python dependencies
- sample_data.csv   Example input file
- generate_sample_csv.py  Script to create a new sample CSV
