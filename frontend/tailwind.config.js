/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        bg: "#0F1720",
        card: "#142130",
        sage: "#5E8B63",
        forest: "#3F6B4B",
        lime: "#C6EF4E",
        bone: "#F4F5EF"
      },
      boxShadow: {
        glow: "0 0 0 1px rgba(198,239,78,.2), 0 20px 60px rgba(41,97,60,.28)",
        soft: "0 12px 32px rgba(8,12,16,.32)"
      },
      borderRadius: {
        xl2: "1.25rem"
      }
    }
  },
  plugins: []
};
