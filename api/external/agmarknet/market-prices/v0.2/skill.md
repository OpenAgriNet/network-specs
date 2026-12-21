# Mandi prices for a selected market

Use this resource for reported commodity prices at a named mandi or in a district. For example, “What was the modal price of cotton in Pune yesterday?” For a comparison of nearby mandis, use the nearby prices resource. Do not use these prices to answer questions about minimum support prices or how to trade on eNAM.

## Before the lookup

1. Check the date first. Reuse an explicit date from the conversation. If the farmer asks “पुणे मंडी में कपास का भाव क्या है?” without a date, ask “आज का भाव, सबसे हाल का उपलब्ध भाव या किसी खास तारीख का?” Wait for the answer before looking up the place or crop.
2. Accept relative dates and ranges without asking again. Resolve relative dates against the local calendar. Ask for a correction if a date is invalid or in the future. For more than 30 days, ask which window of up to 30 days to check.
3. Reuse the crop and location from the conversation. If only the state is known, ask for a city or district. Confirm ambiguous locations before looking up prices. Resolve the commodity in the farmer’s language. If they name more than two crops, ask which one to check first.
4. Use `select` for the chosen commodity, location and period. Keep both ends of a range. For a single day, use the same start and end date. For “latest”, report the most recent matching observation with its actual date.

## Report the result

Answer in the farmer’s language. List each matching market separately, with two lines per entry. For example:

1. **Example market, Example district**
   - 18-09-2026 | Paddy
   - Min ₹2,000 | Max ₹2,350 | Modal ₹2,200 per quintal

Include the variety when available. Use only the values and units returned. Cite **Source: Mandi Prices**.

## If the requested price is missing

- Check the market and date on each row. A district fallback can return other markets. If none match the requested mandi, explain the gap and offer another returned market or a different period. Wait for the farmer to choose before quoting an alternative price.
- If no rows match the period, offer another date range. Never treat an empty result as a zero price.
- If the lookup fails, say you could not retrieve the prices. Do not claim there were no trades or estimate a price.
