# EKS Fargate Deploy

App on EKS Fargate, behind an ALB with HTTPS and autoscaling

## Prerequisites

```bash
export AWS_REGION=sa-east-1 CLUSTER=testing APP_NAME=testing NAMESPACE=default ECR_REPO=testing
export ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
export IMAGE=$ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/$ECR_REPO:latest
```

## 1. Cluster

- EKS cluster with a **Fargate profile** covering `kube-system` and your app's namespace

- Point `kubectl` at the cluster:

  ```bash
  aws eks update-kubeconfig --name $CLUSTER --region $AWS_REGION
  kubectl config current-context
  ```

## 2. Load Balancer Controller

- Creates the ALB from the Ingress

- The ALB goes in public subnets (`kubernetes.io/role/elb=1`)

- Internal load balancers go in private subnets (`kubernetes.io/role/internal-elb=1`)

```bash
eksctl utils associate-iam-oidc-provider --cluster $CLUSTER --region $AWS_REGION --approve
curl -o iam_policy.json https://raw.githubusercontent.com/kubernetes-sigs/aws-load-balancer-controller/main/docs/install/iam_policy.json
aws iam create-policy --policy-name AWSLoadBalancerControllerIAMPolicy --policy-document file://iam_policy.json
eksctl create iamserviceaccount --cluster $CLUSTER --region $AWS_REGION --namespace kube-system \
  --name aws-load-balancer-controller --role-name AmazonEKSLoadBalancerControllerRole \
  --attach-policy-arn arn:aws:iam::$ACCOUNT_ID:policy/AWSLoadBalancerControllerIAMPolicy --approve

VPC_ID=$(aws eks describe-cluster --name $CLUSTER --region $AWS_REGION --query cluster.resourcesVpcConfig.vpcId --output text)
helm repo add eks https://aws.github.io/eks-charts && helm repo update
helm install aws-load-balancer-controller eks/aws-load-balancer-controller -n kube-system \
  --set clusterName=$CLUSTER --set region=$AWS_REGION --set vpcId=$VPC_ID \
  --set serviceAccount.create=false --set serviceAccount.name=aws-load-balancer-controller
```

## 3. Metrics Server
- Required by the HPA
- Install as an EKS add-on with **no custom config** (a `nodeSelector` such as `karpenter.sh/nodepool` blocks it on Fargate)

```bash
aws eks create-addon --cluster-name $CLUSTER --addon-name metrics-server --region $AWS_REGION
```

## 4. Security Groups

| Group | Inbound | Outbound |
|---|---|---|
| ALB SG (`ALB_SG_ID`) | TCP 80, 443 from `0.0.0.0/0` | TCP 8000 to Pod SG |
| Pod SG (`POD_SG_ID`) | TCP 8000 from ALB SG; all from Cluster SG | All |
| Cluster SG | All from itself; all from Pod SG | All |


## 5. HTTPS Certificate

- Request an ACM certificate for your domain, **in the cluster's region**, with DNS validation

## 6. Build and Push

```bash
aws ecr create-repository --repository-name $ECR_REPO --region $AWS_REGION
aws ecr get-login-password --region $AWS_REGION | docker login --username AWS --password-stdin $ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com
docker buildx build --platform linux/amd64 -t $IMAGE --push .
```

## 7. Deploy

```bash
export POD_SG_ID=sg-... ALB_SG_ID=sg-... CERT_ARN=arn:aws:acm:...
envsubst < app.yaml | kubectl apply -f -
```

## 8. Verify
- Allow 1–2 minutes: Fargate boots one VM per pod

```bash
kubectl get pods -n $NAMESPACE -l app=$APP_NAME 
kubectl get ingress,hpa -n $NAMESPACE 
curl https://<your-domain>/health
```

## 9. Logging

```bash
kubectl logs -n $NAMESPACE -l app=$APP_NAME --prefix -f | grep -v /health
```

```bash
kubectl logs -n $NAMESPACE <pod> --previous
```
