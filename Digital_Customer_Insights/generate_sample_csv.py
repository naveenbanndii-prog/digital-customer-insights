"""Creates sample_data.csv using the app's sample data generator."""
import app
df = app.generate_sample_data()
df.to_csv("sample_data.csv", index=False)
print("sample_data.csv created with", len(df), "rows")
