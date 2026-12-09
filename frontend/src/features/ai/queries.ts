import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { getAiStatus, setAiConsent } from '@/api/ai'

export function useAiStatus() {
  return useQuery({ queryKey: ['ai', 'status'], queryFn: getAiStatus, staleTime: 30_000 })
}

export function useAiConsent() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: setAiConsent,
    onSuccess: () => qc.invalidateQueries({ queryKey: ['ai'] }),
  })
}
