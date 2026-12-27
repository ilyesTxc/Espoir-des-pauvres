type Values = Record<string, string>;
type Rule = (value: string, values: Values) => string[];

const required = (label: string): Rule => (value) => value.trim() ? [] : [`The ${label} is required.`];

export const donorRules: Record<string, Rule> = {
  name: required("name of the donor"),
  email: (value) => value && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value) ? ["Enter a valid email address."] : [],
};

export const lineRules: Record<string, Rule> = {
  nature: required("nature of the item"),
  quantity: (value) => /^\d+$/.test(value) && Number(value) >= 1 ? [] : ["The quantity is a whole number, 1 or more."],
  properties: (value) => {
    const malformed = value.split("\n").findIndex((line) => line.trim() && !/^\s*[^:]+\s*:\s*.+$/.test(line));
    return malformed < 0 ? [] : [`Line ${malformed + 1}: write "name: value".`];
  },
};
