# Trains 3 models on data.csv (date-based 80/20 split) and saves metrics, best model and 3 plots.
# Run from the ml/ folder:  python train.py
import json
import numpy as np
import pandas as pd
import joblib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

df = pd.read_csv('data.csv', parse_dates=['date'])
y = df['demand_litres']
X = pd.get_dummies(df[['ward', 'population', 'temp', 'rainfall', 'is_weekend', 'is_holiday', 'month']],
                   columns=['ward'], drop_first=True)

# split by date, not randomly
dates = np.sort(df['date'].unique())
cut = dates[int(len(dates) * 0.8)]
tr = df['date'] < cut
te = ~tr
Xtr, Xte, ytr, yte = X[tr], X[te], y[tr], y[te]
print('train rows:', len(Xtr), '| test rows:', len(Xte), '| test starts:', str(cut)[:10])

models = {
    'LinearRegression': LinearRegression(),
    'RandomForestRegressor': RandomForestRegressor(n_estimators=200, random_state=42, n_jobs=-1),
    'GradientBoostingRegressor': GradientBoostingRegressor(random_state=42),
}
rows, fitted = [], {}
for name, m in models.items():
    m.fit(Xtr, ytr)
    p = m.predict(Xte)
    rows.append([name, mean_absolute_error(yte, p), np.sqrt(mean_squared_error(yte, p)), r2_score(yte, p)])
    fitted[name] = m
res = pd.DataFrame(rows, columns=['Model', 'MAE', 'RMSE', 'R2']).round({'MAE': 2, 'RMSE': 2, 'R2': 4})
res.to_csv('results.csv', index=False)
print('\nModel Evaluation Results:')
print(res.to_string(index=False))

best = res.sort_values('RMSE').iloc[0]['Model']
joblib.dump(fitted[best], 'best_model.joblib')
json.dump(list(X.columns), open('feature_columns.json', 'w'))
print('\nBest model (%s) saved to best_model.joblib' % best)

# plot 1: predicted vs actual for one ward in the test period
ward = df['ward'].value_counts().index[0]
sel = te & (df['ward'] == ward)
pb = fitted[best].predict(X[sel])
plt.figure(figsize=(10, 5))
plt.plot(df.loc[sel, 'date'], df.loc[sel, 'demand_litres'], label='Actual demand', alpha=0.8)
plt.plot(df.loc[sel, 'date'], pb, '--', label='Predicted (%s)' % best, alpha=0.9)
plt.title('Water Demand Forecast - Ward: %s (Test Period)' % ward)
plt.xlabel('Date'); plt.ylabel('Demand (Litres)'); plt.xticks(rotation=30); plt.legend(); plt.tight_layout()
plt.savefig('predicted_vs_actual.png', dpi=150); plt.close()

# plot 2: RMSE comparison
plt.figure(figsize=(7, 4))
plt.bar(res['Model'], res['RMSE'], color='gray')
plt.title('Model Comparison (RMSE, lower is better)'); plt.ylabel('RMSE (Litres)'); plt.xticks(rotation=15); plt.tight_layout()
plt.savefig('model_comparison.png', dpi=150); plt.close()

# plot 3: feature importance of the better tree model
trees = res[res['Model'] != 'LinearRegression'].sort_values('RMSE')
tname = trees.iloc[0]['Model']
imp = pd.Series(fitted[tname].feature_importances_, index=X.columns).sort_values().tail(12)
plt.figure(figsize=(8, 5))
imp.plot(kind='barh', color='gray')
plt.title('Feature Importance (%s)' % tname); plt.tight_layout()
plt.savefig('feature_importance.png', dpi=150); plt.close()
print('Saved predicted_vs_actual.png, model_comparison.png, feature_importance.png')
