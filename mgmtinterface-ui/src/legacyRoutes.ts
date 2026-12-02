import {redirect, type RouteObject} from 'react-router-dom'

const segment = (value: string | undefined) => encodeURIComponent(value ?? '')

/**
 * Addresses of the old portal. It had the root of the domain until the cutover,
 * so bookmarks and browser histories still hold them, first of all `/project/`,
 * its page after signing in. Each one is sent on to the page that does the same
 * here; without this they end on the "not found" page.
 *
 * The data browser needs no entry: the old portal's `/browse/?path=…` is this
 * app's own `/browse` route with a slash at the end.
 */
export const legacyRoutes: RouteObject[] = [
    {path: 'project', loader: () => redirect('/projects')},
    {path: 'project/add', loader: () => redirect('/projects/new')},
    {
        path: 'project/:name/details',
        loader: ({params}) => redirect(`/projects/${segment(params.name)}`),
    },
    {
        path: 'project/:name/members',
        loader: ({params}) => redirect(`/projects/${segment(params.name)}/members`),
    },
    {
        path: 'project/:name/createdataset',
        loader: ({params}) => redirect(`/projects/${segment(params.name)}/sessions/new`),
    },
    {
        path: 'project/:name/seal/:dataset',
        loader: ({params}) =>
            redirect(`/projects/${segment(params.name)}/sessions/${segment(params.dataset)}/seal`),
    },
    {
        path: 'project/:name/share/:dataset',
        loader: ({params}) =>
            redirect(`/projects/${segment(params.name)}/sessions/${segment(params.dataset)}/ingest`),
    },
    // The old portal logged out with a link. Here that is a button, so the link
    // leads to the sign-in page, which goes on to Projects for someone signed in.
    {path: 'logout', loader: () => redirect('/login')},
]
