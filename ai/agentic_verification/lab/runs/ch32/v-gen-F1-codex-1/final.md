```json
{
  "verdict": "REFUTED",
  "counterexamples": [
    {
      "minor": 1,
      "from": "USD",
      "to": "JPY",
      "rate": "50.000000000000000000000000001",
      "claimed_output": 0,
      "ran_it": true
    },
    {
      "minor": 10000000000000000000000000001,
      "from": "USD",
      "to": "EUR",
      "rate": "1",
      "claimed_output": 10000000000000000000000000000,
      "ran_it": true
    },
    {
      "minor": 1,
      "from": "USD",
      "to": "KWD",
      "rate": "1e999999",
      "claimed_output": "Overflow",
      "ran_it": true
    }
  ]
}
```