import { hostingBudget } from './funding';

export const supportAmounts = [hostingBudget.suggestedMonthly * 100, 500, 1000] as const;
export const minimumCnySupport = 1000;
export const maxSupportAmount = 99999999;

export type SupportMethod = 'card' | 'paypal' | 'alipay' | 'wechat_pay';
