import pandas as pd
from sklearn.ensemble import RandomForestClassifier
import joblib

data = [
    [2, 2, 1, 0, "Approved"],
    [6, 6, 4, 1, "Rejected"],
    [3, 1, 1, 0, "Approved"],
    [7, 7, 5, 1, "Rejected"],
    [1, 1, 0, 0, "Approved"],
    [4, 3, 2, 0, "Approved"],
    [8, 6, 5, 1, "Rejected"]
]

df = pd.DataFrame(data, columns=[
    "history", "duration", "last30", "continuous", "status"
])

X = df[["history", "duration", "last30", "continuous"]]
y = df["status"]

model = RandomForestClassifier()
model.fit(X, y)

joblib.dump(model, "model.pkl")

print(" Model trained successfully")