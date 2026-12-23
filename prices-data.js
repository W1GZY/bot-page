/* Comparison table prices for the landing page.

   The "Monthly plan price (USD)" row is rendered from this object by index.js,
   so a vendor price change is one edit here, not a hunt through index.html.
   Keys match each price cell's data-price-for attribute. Each entry carries:

     price  - displayed amount, e.g. '$5.00' or 'Free'
     period - suffix shown after the amount, e.g. '/m' (optional)
     url    - vendor pricing page the amount links to (optional)
     free   - true draws the green Free badge instead of a link

   The one config source for these claims: edit price, period or url here and
   the page follows. Keep the vendor link with the price so the claim can be
   checked at its source. */
const comparisonPrices = {
    seanbot: { price: 'Free', free: true },
    dyno: { price: '$5.00', period: '/m', url: 'https://dyno.gg/premium' },
    carlbot: { price: '$7.99', period: '/m*', url: 'https://www.patreon.com/cw/carlbot/membership' },
    mee6: { price: '$11.99', period: '/m', url: 'https://mee6.xyz/en/premium' },
    probot: { price: '$5.00', period: '/m', url: 'https://probot.io/pricing' }
};
