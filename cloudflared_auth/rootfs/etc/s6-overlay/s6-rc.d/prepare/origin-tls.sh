# Origin trust policy for locally managed tunnels.
AUTH_TLS_ROUTES='[]'

validateOriginTlsPolicy() {
    local service="$1" skip="$2" name="$3" ca="$4"
    TLS_CA_PATH=""
    [[ "$skip" == true || "$skip" == false ]] ||
        bashio::exit.nok "Origin TLS skip-verify must be a boolean"
    if [[ "$service" != https://* ]]; then
        if [[ "$skip" == true || -n "$name" || -n "$ca" ]]; then
            bashio::exit.nok "Origin TLS options require an HTTPS service"
        fi
        return 0
    fi
    if [[ -n "$name" ]] &&
        ! [[ "$name" =~ ^[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?(\.[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?)*$ && ${#name} -le 253 ]]; then
        bashio::exit.nok "Invalid origin TLS certificate hostname"
    fi
    if [[ -n "$ca" ]]; then
        [[ "$skip" == false ]] ||
            bashio::exit.nok "A custom origin CA cannot be combined with skip-verify"
        [[ "$ca" =~ ^[A-Za-z0-9][A-Za-z0-9_.-]*\.pem$ ]] ||
            bashio::exit.nok "Origin CA must be a PEM filename in the app config directory"
        local root="${AUTH_CA_ROOT:-/config}"
        local resolved
        resolved="$(realpath -e -- "$root/$ca" 2>/dev/null)" ||
            bashio::exit.nok "Configured origin CA file does not exist"
        [[ "$resolved" == "$root/$ca" && -f "$resolved" && -r "$resolved" ]] ||
            bashio::exit.nok "Origin CA must be a readable regular file in the app config directory"
        TLS_CA_PATH="$resolved"
    fi
}

appendDirectTlsRoute() {
    local hostname="$1" service="$2" skip="$3" name="$4" ca="$5"
    validateOriginTlsPolicy "$service" "$skip" "$name" "$ca"
    [[ "$service" == https://* ]] || return 0
    if [[ "$skip" == true ]]; then
        bashio::log.warning "Explicit origin TLS verification exception for ${hostname:-catch-all}"
    fi
    AUTH_TLS_ROUTES="$(jq -nc --argjson routes "$AUTH_TLS_ROUTES" \
        --arg host "$hostname" --arg service "$service" --argjson skip "$skip" \
        --arg name "$name" --arg ca "$TLS_CA_PATH" \
        '$routes + [{hostname: $host, service: $service,
          originRequest: ({noTLSVerify: $skip}
            + (if $name == "" then {} else {originServerName: $name} end)
            + (if $ca == "" then {} else {caPool: $ca} end))}]')" ||
        bashio::exit.nok "Cannot build verified origin TLS policy"
}

applyOriginTlsPolicies() {
    local config_path="$1" temporary
    temporary="$(mktemp "${config_path}.tls.XXXXXX")" ||
        bashio::exit.nok "Cannot create temporary TLS configuration"
    # Replace upstream's global noTLSVerify=true on every route, preserving
    # unrelated originRequest parameters. Explicit policy matches exactly
    # one expected hostname AND service (including the unnamed catch-all).
    if ! jq -e --argjson routes "$AUTH_TLS_ROUTES" '
        (.ingress | type == "array") and
        (. as $config | all($routes[]; . as $route |
          ([$config.ingress[] | select((.hostname // "") == $route.hostname
            and .service == $route.service)] | length == 1)))
    ' "$config_path" >/dev/null; then
        rm -f "$temporary"
        bashio::exit.nok "Origin TLS policy does not match generated ingress"
    fi
    if ! jq --argjson routes "$AUTH_TLS_ROUTES" '
        .ingress |= map(
          .originRequest |= ((. // {}) + {noTLSVerify: false})
          | . as $entry
          | reduce ($routes[] | select(.hostname == ($entry.hostname // "")
              and .service == $entry.service)) as $policy
              (. ; .originRequest += $policy.originRequest)
        )
    ' "$config_path" >"$temporary"; then
        rm -f "$temporary"
        bashio::exit.nok "Cannot apply verified origin TLS configuration"
    fi
    chmod 600 "$temporary" && mv -f "$temporary" "$config_path" ||
        bashio::exit.nok "Cannot install verified origin TLS configuration"
}

prepareStandardTlsRoutes() {
    local options prefix hostname service skip name ca
    options="$(bashio::app.config)" ||
        bashio::exit.nok "Cannot read origin TLS options"
    for prefix in ha catch_all; do
        if [[ "$prefix" == ha ]]; then
            hostname="$external_hostname"
            service=""
            [[ -z "$hostname" ]] || service="$ha_url"
        else
            hostname=""
            service="$(jq -r '.catch_all_service // ""' <<<"$options")"
        fi
        skip="$(jq -r --arg key "${prefix}_origin_tls_skip_verify" '.[$key] // false' <<<"$options")"
        name="$(jq -r --arg key "${prefix}_origin_tls_server_name" '.[$key] // ""' <<<"$options")"
        ca="$(jq -r --arg key "${prefix}_origin_tls_ca" '.[$key] // ""' <<<"$options")"
        appendDirectTlsRoute "$hostname" "$service" "$skip" "$name" "$ca"
    done
}
