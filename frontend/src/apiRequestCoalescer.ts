type FetcherIdentity = (input: RequestInfo | URL, init?: RequestInit) => Promise<Response>;

const inFlightRequests = new WeakMap<FetcherIdentity, Map<string, Promise<unknown>>>();
const requestScopeIds = new WeakMap<object, number>();
let nextRequestScopeId = 1;

function scopedRequestKey(key: string, scope?: object) {
  if (!scope) return key;
  let scopeId = requestScopeIds.get(scope);
  if (!scopeId) {
    scopeId = nextRequestScopeId++;
    requestScopeIds.set(scope, scopeId);
  }
  return `${key}::scope:${scopeId}`;
}

export function coalesceRequest<T>(fetcher: FetcherIdentity, key: string, load: () => Promise<T>, scope?: object): Promise<T> {
  let requests = inFlightRequests.get(fetcher);
  if (!requests) {
    requests = new Map();
    inFlightRequests.set(fetcher, requests);
  }

  const requestKey = scopedRequestKey(key, scope);
  const existing = requests.get(requestKey);
  if (existing) return existing as Promise<T>;

  const request = load().finally(() => {
    if (requests.get(requestKey) === request) requests.delete(requestKey);
  });
  requests.set(requestKey, request);
  return request;
}
