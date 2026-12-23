import { beforeAll, describe, expect, it, vi } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { F2IntelligencePanel } from '../src/components/subscriptions/F2IntelligencePanel'
import { subscriptionsApi } from '../src/api/endpoints'

beforeAll(() => {
  globalThis.ResizeObserver = class ResizeObserver {
    observe() {}
    unobserve() {}
    disconnect() {}
  }
})

vi.mock('../src/api/endpoints', () => ({
  subscriptionsApi: {
    intelligence: vi.fn(),
    estimateSavings: vi.fn(),
    review: vi.fn(),
    mergeMerchant: vi.fn(),
    demoPreview: vi.fn(),
    demoRun: vi.fn(),
    demoReset: vi.fn(),
  },
}))

describe('F2SubscriptionIntelligence UI', () => {
  it('renders recurring monthly/annual costs, price increase alerts, and forgotten flags from API data', async () => {
    vi.mocked(subscriptionsApi.intelligence).mockResolvedValue({
      data: {
        demo_mode: false,
        summary: {
          total_monthly_commitments: 448,
          estimated_annual_cost: 5376,
          recurring_count: 2,
          possible_count: 0,
          irregular_repeated_count: 1,
          price_increase_subscriptions: 1,
          price_increase_events_count: 2,
          potentially_forgotten_count: 1,
          highest_recurring_payment: { merchant: 'Netflix', monthly_cost: 299, annual_cost: 3588 },
          potential_monthly_savings: 149,
          potential_annual_savings: 1788,
          lifetime_spending: 1542,
          overlap_group_count: 1,
          predicted_next_30_days_total: 448,
          due_within_7_days_count: 1,
          has_sufficient_prediction_data: true,
          prediction_message: null,
          salary_share_percent: 0.6,
          transaction_count: 12,
        },
        recurring_payments: [
          {
            recurring_id: 'rec_1',
            merchant: 'Netflix',
            classification: 'confirmed_recurring',
            frequency: 'monthly',
            occurrence_count: 4,
            distinct_months_count: 4,
            intervals_days: [31, 28, 31],
            avg_interval_days: 30,
            confidence: 0.96,
            latest_amount: 299,
            monthly_cost: 299,
            annual_cost: 3588,
            previous_annual_cost: 2988,
            annual_cost_increase: 600,
            historical_total: 946,
            last_payment_date: '2026-11-05',
            next_expected_date: '2026-12-05',
            price_trend: 'price_increase',
            has_price_increase: true,
            increase_count: 2,
            previous_price: 249,
            current_price: 299,
            first_price: 199,
            absolute_increase: 50,
            percentage_increase: 20.08,
            price_change_events: [
              {
                event_type: 'price_increase',
                date: '2026-10-05',
                month: '2026-10',
                previous_price: 199,
                new_price: 249,
                absolute_change: 50,
                percent_change: 25.13,
                message: 'Netflix increased from ₹199.00 to ₹249.00 in 2026-10, a 25.13% increase.',
              },
              {
                event_type: 'price_increase',
                date: '2026-11-05',
                month: '2026-11',
                previous_price: 249,
                new_price: 299,
                absolute_change: 50,
                percent_change: 20.08,
                message: 'Netflix increased from ₹249.00 to ₹299.00 in 2026-11, a 20.08% increase.',
              },
            ],
            historical_progression: [],
            price_alerts: [],
            requires_price_review: false,
            is_potentially_forgotten: false,
            forgotten_label: null,
            forgotten_reasons: [],
            explanation: 'Netflix was identified as recurring monthly payment.',
            matched_transactions: [],
            categories: ['Subscriptions'],
            user_status: 'unreviewed',
            notes: '',
            confirmed_by_user: true,
            dismissed: false,
          },
          {
            recurring_id: 'rec_2',
            merchant: 'YouTube Premium',
            classification: 'confirmed_recurring',
            frequency: 'monthly',
            occurrence_count: 4,
            distinct_months_count: 4,
            intervals_days: [30, 31, 30],
            avg_interval_days: 30.3,
            confidence: 0.94,
            latest_amount: 149,
            monthly_cost: 149,
            annual_cost: 1788,
            previous_annual_cost: null,
            annual_cost_increase: 0,
            historical_total: 596,
            last_payment_date: '2026-11-14',
            next_expected_date: '2026-12-14',
            price_trend: 'stable',
            has_price_increase: false,
            increase_count: 0,
            previous_price: 149,
            current_price: 149,
            first_price: 149,
            absolute_increase: 0,
            percentage_increase: 0,
            price_change_events: [],
            historical_progression: [],
            price_alerts: [],
            requires_price_review: false,
            is_potentially_forgotten: true,
            forgotten_label: 'Potentially Forgotten Subscription',
            review_flag: 'Review Needed',
            forgotten_reasons: ['Unreviewed recurring payment'],
            explanation: 'YouTube Premium was identified as recurring monthly payment.',
            matched_transactions: [],
            categories: ['Subscriptions'],
            user_status: 'unreviewed',
            notes: '',
            confirmed_by_user: true,
            dismissed: false,
          },
        ],
        duplicate_overlaps: [
          {
            category: 'Streaming',
            flag: 'Possible Overlap',
            service_count: 2,
            combined_monthly_cost: 448,
            combined_annual_cost: 5376,
            message: 'You may be paying for similar services. Review whether you need all of them.',
            services: [
              {
                recurring_id: 'rec_1',
                merchant: 'Netflix',
                monthly_cost: 299,
                annual_cost: 3588,
                billing_frequency: 'monthly',
                last_payment_date: '2026-11-05',
              },
              {
                recurring_id: 'rec_2',
                merchant: 'YouTube Premium',
                monthly_cost: 149,
                annual_cost: 1788,
                billing_frequency: 'monthly',
                last_payment_date: '2026-11-14',
              },
            ],
          },
        ],
        future_predictions: [
          {
            recurring_id: 'rec_1',
            payee: 'Netflix',
            service_category: 'Streaming',
            expected_date: '2026-12-05',
            days_until_due: 5,
            due_within_7_days: true,
            estimated_amount: 299,
            frequency: 'monthly',
            last_charged_date: '2026-11-05',
          },
        ],
        possible_recurring: [],
        irregular_repeated_spending: [],
        price_increase_alerts: [
          {
            recurring_id: 'rec_1',
            merchant: 'Netflix',
            first_price: 199,
            previous_price: 249,
            current_price: 299,
            absolute_increase: 50,
            percentage_increase: 20.08,
            increase_count: 2,
            previous_annual_cost: 2988,
            annual_cost: 3588,
            annual_cost_increase: 600,
            events: [
              {
                event_type: 'price_increase',
                date: '2026-10-05',
                month: '2026-10',
                previous_price: 199,
                new_price: 249,
                absolute_change: 50,
                percent_change: 25.13,
                message: 'Netflix increased from ₹199.00 to ₹249.00 in 2026-10, a 25.13% increase.',
              },
            ],
          },
        ],
        monthly_timeline: [{ month: '2026-10', subscription_spend: 398 }],
        uncertain_merchant_groups: [],
        insights: [{ type: 'commitment', title: 'Monthly Commitments', message: '₹448/mo total.' }],
      },
    } as any)

    vi.mocked(subscriptionsApi.estimateSavings).mockResolvedValue({
      data: {
        is_estimate: true,
        selected_count: 1,
        selected_merchants: [],
        potential_monthly_savings: 149,
        potential_annual_savings: 1788,
        disclaimer: 'Estimates only.',
      },
    } as any)

    render(
      <MemoryRouter>
        <F2IntelligencePanel />
      </MemoryRouter>
    )

    await waitFor(() => {
      expect(screen.getByText('Recurring Price Increase Alerts')).toBeInTheDocument()
      expect(screen.getAllByText('Netflix').length).toBeGreaterThan(0)
      expect(screen.getAllByText('YouTube Premium').length).toBeGreaterThan(0)
      expect(screen.getAllByText('Review Needed').length).toBeGreaterThan(0)
      expect(screen.getByText('Potentially Forgotten Subscription')).toBeInTheDocument()
      expect(screen.getAllByText('Possible Overlap').length).toBeGreaterThan(0)
      expect(screen.getByText('You may be paying for similar services. Review whether you need all of them.')).toBeInTheDocument()
      expect(screen.getByText('Due in 5d (≤7d)')).toBeInTheDocument()
      expect(screen.getByText('Preview Sample CSV')).toBeInTheDocument()
      expect(screen.getByText('Load Sample Statement')).toBeInTheDocument()
    })
  })

  it('shows Not enough data to predict when there is insufficient recurring history', async () => {
    vi.mocked(subscriptionsApi.intelligence).mockResolvedValue({
      data: {
        demo_mode: false,
        summary: {
          total_monthly_commitments: 0,
          estimated_annual_cost: 0,
          lifetime_spending: 0,
          recurring_count: 0,
          possible_count: 0,
          irregular_repeated_count: 0,
          price_increase_subscriptions: 0,
          price_increase_events_count: 0,
          potentially_forgotten_count: 0,
          overlap_group_count: 0,
          predicted_next_30_days_total: 0,
          due_within_7_days_count: 0,
          has_sufficient_prediction_data: false,
          prediction_message: 'Not enough data to predict',
          highest_recurring_payment: null,
          potential_monthly_savings: 0,
          potential_annual_savings: 0,
          salary_share_percent: null,
          transaction_count: 1,
        },
        recurring_payments: [],
        duplicate_overlaps: [],
        future_predictions: [],
        possible_recurring: [],
        irregular_repeated_spending: [],
        price_increase_alerts: [],
        monthly_timeline: [],
        uncertain_merchant_groups: [],
        insights: [],
      },
    } as any)

    render(
      <MemoryRouter>
        <F2IntelligencePanel />
      </MemoryRouter>
    )

    await waitFor(() => {
      expect(screen.getByText('Not enough data to predict')).toBeInTheDocument()
    })
  })
})
